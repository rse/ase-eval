package filestore;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletOutputStream;
import jakarta.servlet.WriteListener;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpServletResponseWrapper;

import java.io.IOException;
import java.sql.SQLException;
import java.time.Instant;
import java.util.logging.Level;
import java.util.logging.Logger;

/** Checks the API key, and logs the requests for files. */
@WebFilter({ "/files/*", "/usage" })
public class AccessFilter extends HttpFilter {

    private static final Logger LOG = Logger.getLogger(AccessFilter.class.getName());

    @Override
    protected void doFilter(HttpServletRequest request, HttpServletResponse response, FilterChain chain) throws IOException, ServletException {
        Instant         started = Instant.now();
        boolean         files   = request.getServletPath().equals("/files");
        boolean         write   = request.getMethod().equals("PUT") || request.getMethod().equals("DELETE");
        Counter         counter = new Counter(response);
        Database.Client client  = null;
        boolean         failed  = true;
        try {
            try {
                client = Database.client(request.getHeader("X-Api-Key"));
                if (client == null) {
                    response.setHeader("WWW-Authenticate", "ApiKey");
                    response.sendError(401);
                }
                else if (files && write && !client.canWrite())
                    response.sendError(403);
                else {
                    request.setAttribute("client", client.name());
                    chain.doFilter(request, counter);
                }
            }
            catch (SQLException e) {
                LOG.log(Level.WARNING, "no access to the database", e);
                response.sendError(503);
            }
            failed = false;
        }
        finally {
            if (files) {
                int status = failed && !response.isCommitted() ? 500 : response.getStatus();
                try {
                    Database.log(client == null ? null : client.name(), request.getMethod(),
                        request.getPathInfo() == null ? "" : request.getPathInfo(), status, counter.bytes, started);
                }
                catch (SQLException e) {
                    LOG.log(Level.WARNING, "cannot log a request", e);
                }
            }
        }
    }

    /** Counts the bytes of the body. */
    private static class Counter extends HttpServletResponseWrapper {

        private long                bytes;
        private ServletOutputStream stream;

        Counter(HttpServletResponse response) {
            super(response);
        }

        @Override
        public ServletOutputStream getOutputStream() throws IOException {
            if (stream == null) {
                ServletOutputStream target = super.getOutputStream();
                stream = new ServletOutputStream() {

                    @Override
                    public void write(int b) throws IOException {
                        target.write(b);
                        bytes++;
                    }

                    @Override
                    public void write(byte[] data, int offset, int length) throws IOException {
                        target.write(data, offset, length);
                        bytes += length;
                    }

                    @Override
                    public void flush() throws IOException {
                        target.flush();
                    }

                    @Override
                    public boolean isReady() {
                        return target.isReady();
                    }

                    @Override
                    public void setWriteListener(WriteListener listener) {
                        target.setWriteListener(listener);
                    }
                };
            }
            return stream;
        }
    }
}
