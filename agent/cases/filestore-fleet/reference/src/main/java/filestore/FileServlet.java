package filestore;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import javax.naming.InitialContext;
import javax.naming.NamingException;

/** Offers the files of a directory. */
@WebServlet("/files/*")
public class FileServlet extends HttpServlet {

    private static final int BUFFER = 64 * 1024;

    private record State(long size, FileTime modified, Object key) {
    }

    private record Known(State state, String etag) {
    }

    private final transient Map<Path, Known> known = new ConcurrentHashMap<>();
    private final transient Object[]         locks = new Object[64];
    private transient Path                   root;

    /** A file opened for reading, with the values which belong to exactly its bytes. */
    private record Opened(FileChannel channel, long size, Instant modified, String etag) implements AutoCloseable {

        @Override
        public void close() throws IOException {
            channel.close();
        }
    }

    @Override
    public void init() throws ServletException {
        try {
            root = Path.of((String) new InitialContext().lookup("java:comp/env/files/dir")).toRealPath();
        }
        catch (NamingException | IOException e) {
            throw new ServletException("no directory \"files/dir\"", e);
        }
        for (int i = 0; i < locks.length; i++)
            locks[i] = new Object();
    }

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws IOException {
        send(request, response, true);
    }

    @Override
    protected void doHead(HttpServletRequest request, HttpServletResponse response) throws IOException {
        send(request, response, false);
    }

    private void send(HttpServletRequest request, HttpServletResponse response, boolean body) throws IOException {
        Path path = resolve(request);
        try (Opened file = path == null ? null : open(path)) {
            if (file == null) {
                response.sendError(404);
                return;
            }
            int failed = Preconditions.evaluate(name -> header(request, name), true, file.etag(), file.modified());
            if (failed == 412) {
                response.sendError(412);
                return;
            }
            response.setHeader("ETag", file.etag());
            response.setHeader("Last-Modified", Preconditions.format(file.modified()));
            if (failed == 304) {
                response.setStatus(304);
                return;
            }
            response.setHeader("Accept-Ranges", "bytes");
            String type = getServletContext().getMimeType(path.getFileName().toString());
            if (type == null)
                type = "application/octet-stream";
            List<Ranges.Range> ranges = null;
            if (body && Preconditions.ifRange(request.getHeader("If-Range"), file.etag(), file.modified()))
                ranges = Ranges.parse(header(request, "Range"), file.size());
            if (ranges == null) {
                response.setContentType(type);
                response.setContentLengthLong(file.size());
                if (body)
                    copy(file, new Ranges.Range(0, file.size() - 1), response.getOutputStream());
            }
            else if (ranges.isEmpty()) {
                response.setHeader("Content-Range", "bytes */" + file.size());
                response.sendError(416);
            }
            else if (ranges.size() == 1) {
                response.setStatus(206);
                response.setContentType(type);
                response.setContentLengthLong(ranges.get(0).length());
                response.setHeader("Content-Range", contentRange(ranges.get(0), file.size()));
                copy(file, ranges.get(0), response.getOutputStream());
            }
            else {
                String boundary = UUID.randomUUID().toString();
                response.setStatus(206);
                response.setContentType("multipart/byteranges; boundary=" + boundary);
                OutputStream out = response.getOutputStream();
                for (Ranges.Range range : ranges) {
                    out.write(("\r\n--" + boundary + "\r\nContent-Type: " + type + "\r\nContent-Range: "
                        + contentRange(range, file.size()) + "\r\n\r\n").getBytes(StandardCharsets.ISO_8859_1));
                    copy(file, range, out);
                }
                out.write(("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.ISO_8859_1));
            }
        }
    }

    @Override
    protected void doPut(HttpServletRequest request, HttpServletResponse response) throws IOException {
        if (request.getHeader("Content-Range") != null) {
            response.sendError(400);
            return;
        }
        Path path = resolve(request);
        if (path == null) {
            response.sendError(404);
            return;
        }
        if (path.equals(root) || Files.isDirectory(path) || !Files.isDirectory(path.getParent())) {
            response.sendError(409);
            return;
        }
        Path temp = Files.createTempFile(path.getParent(), ".upload-", ".tmp");
        try {
            MessageDigest digest = sha256();
            try (InputStream in = request.getInputStream(); OutputStream out = Files.newOutputStream(temp)) {
                byte[] buffer = new byte[BUFFER];
                for (int n = in.read(buffer); n >= 0; n = in.read(buffer)) {
                    digest.update(buffer, 0, n);
                    out.write(buffer, 0, n);
                }
            }
            String etag = quoted(digest);
            synchronized (lock(path)) {
                boolean exists = Files.isRegularFile(path);
                int     failed = check(request, path);
                if (failed != 0) {
                    response.sendError(failed);
                    return;
                }
                if (Files.isDirectory(path)) {
                    response.sendError(409);
                    return;
                }
                Files.move(temp, path, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
                response.setStatus(exists ? 204 : 201);
                response.setHeader("ETag", etag);
            }
        }
        finally {
            Files.deleteIfExists(temp);
        }
    }

    @Override
    protected void doDelete(HttpServletRequest request, HttpServletResponse response) throws IOException {
        Path path = resolve(request);
        if (path == null) {
            response.sendError(404);
            return;
        }
        synchronized (lock(path)) {
            boolean exists = Files.isRegularFile(path);
            int     failed = check(request, path);
            if (failed != 0)
                response.sendError(failed);
            else if (!exists)
                response.sendError(404);
            else {
                Files.delete(path);
                known.remove(path);
                response.setStatus(204);
            }
        }
    }

    private int check(HttpServletRequest request, Path path) throws IOException {
        if (header(request, "If-Match") == null && header(request, "If-None-Match") == null && header(request, "If-Unmodified-Since") == null)
            return 0;
        try (Opened file = open(path)) {
            return Preconditions.evaluate(name -> header(request, name), false,
                file == null ? null : file.etag(), file == null ? null : file.modified());
        }
    }

    private Object lock(Path path) {
        return locks[Math.floorMod(path.hashCode(), locks.length)];
    }

    /** All lines of a header as one list. */
    private static String header(HttpServletRequest request, String name) {
        List<String> lines = java.util.Collections.list(request.getHeaders(name));
        return lines.isEmpty() ? null : String.join(", ", lines);
    }

    /** The path of a request, or null if it is none which is offered. */
    private Path resolve(HttpServletRequest request) throws IOException {
        String info = request.getPathInfo();
        if (info == null || info.equals("/"))
            return root;
        if (info.endsWith("/"))
            return Files.isDirectory(root.resolve(info.substring(1))) ? resolve(info.substring(1, info.length() - 1)) : null;
        return resolve(info.substring(1));
    }

    private Path resolve(String name) throws IOException {
        for (String segment : name.split("/", -1))
            if (segment.isEmpty() || segment.startsWith("."))
                return null;
        try {
            Path path = root.resolve(name);
            Path real = Files.exists(path) ? path.toRealPath() : path;
            if (!Files.exists(path)) {
                Path parent = path.getParent();
                if (Files.isSymbolicLink(path) || Files.exists(parent) && !parent.toRealPath().startsWith(root))
                    return null;
            }
            return real.startsWith(root) ? real : null;
        }
        catch (InvalidPathException | NoSuchFileException e) {
            return null;
        }
    }

    private static State state(Path path) throws IOException {
        BasicFileAttributes attributes = Files.readAttributes(path, BasicFileAttributes.class);
        return attributes.isRegularFile() ? new State(attributes.size(), attributes.lastModifiedTime(), attributes.fileKey()) : null;
    }

    private Opened open(Path path) throws IOException {
        while (true) {
            FileChannel channel = null;
            try {
                State before = state(path);
                if (before == null)
                    return null;
                channel = FileChannel.open(path, StandardOpenOption.READ);
                Known  entry = known.get(path);
                String etag  = entry != null && entry.state().equals(before) ? entry.etag() : hash(channel);
                if (before.equals(state(path))) {
                    known.put(path, new Known(before, etag));
                    Opened opened = new Opened(channel, before.size(), before.modified().toInstant(), etag);
                    channel = null;
                    return opened;
                }
            }
            catch (NoSuchFileException e) {
                return null;
            }
            finally {
                if (channel != null)
                    channel.close();
            }
        }
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        }
        catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static String quoted(MessageDigest digest) {
        return "\"" + HexFormat.of().formatHex(digest.digest()) + "\"";
    }

    private static String hash(FileChannel channel) throws IOException {
        MessageDigest digest = sha256();
        ByteBuffer    buffer = ByteBuffer.allocate(BUFFER);
        for (long position = 0;; position += buffer.limit()) {
            buffer.clear();
            if (channel.read(buffer, position) < 0)
                return quoted(digest);
            digest.update(buffer.flip());
        }
    }

    private static String contentRange(Ranges.Range range, long size) {
        return "bytes " + range.first() + "-" + range.last() + "/" + size;
    }

    private static void copy(Opened file, Ranges.Range range, OutputStream out) throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(BUFFER);
        for (long position = range.first(); position <= range.last(); position += buffer.limit()) {
            buffer.clear().limit((int) Math.min(BUFFER, range.last() - position + 1));
            if (file.channel().read(buffer, position) < 0)
                throw new IOException("the file became shorter");
            buffer.flip();
            out.write(buffer.array(), 0, buffer.limit());
        }
    }
}
