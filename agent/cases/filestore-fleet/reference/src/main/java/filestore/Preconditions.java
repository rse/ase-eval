package filestore;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoField;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The preconditions of RFC 9110, section 13. */
public final class Preconditions {

    private static final Pattern TAG = Pattern.compile("\\G\\s*(?:(W/)?(\"[^\"]*\"))?\\s*(?:,|$)");

    private static final List<DateTimeFormatter> DATES = List.of(
        DateTimeFormatter.ofPattern("EEE, dd MMM yyyy HH:mm:ss 'GMT'", Locale.US),
        new DateTimeFormatterBuilder().appendPattern("EEEE, dd-MMM-").appendValueReduced(ChronoField.YEAR, 2, 2, 1970)
            .appendPattern(" HH:mm:ss 'GMT'").toFormatter(Locale.US),
        DateTimeFormatter.ofPattern("EEE MMM ppd HH:mm:ss yyyy", Locale.US));

    private Preconditions() {
    }

    /** The status of a failed precondition, else 0; "etag" is null if there is no file. */
    public static int evaluate(Function<String, String> headers, boolean read, String etag, Instant modified) {
        Instant second  = modified == null ? null : Instant.ofEpochSecond(modified.getEpochSecond());
        String  match   = headers.apply("If-Match");
        Instant since   = date(headers.apply("If-Unmodified-Since"));
        if (match != null) {
            if (!matches(match, etag, true))
                return 412;
        }
        else if (since != null && second != null && second.isAfter(since))
            return 412;
        String noneMatch = headers.apply("If-None-Match");
        since = date(headers.apply("If-Modified-Since"));
        if (noneMatch != null) {
            if (matches(noneMatch, etag, false))
                return read ? 304 : 412;
        }
        else if (read && since != null && second != null && !second.isAfter(since))
            return 304;
        return 0;
    }

    /** Whether "Range" counts. */
    public static boolean ifRange(String header, String etag, Instant modified) {
        if (header == null)
            return true;
        if (header.strip().startsWith("\"") || header.strip().startsWith("W/"))
            return header.strip().equals(etag);
        Instant date = date(header);
        return date != null && date.getEpochSecond() == modified.getEpochSecond();
    }

    private static boolean matches(String header, String etag, boolean strong) {
        if (etag == null)
            return false;
        if (header.strip().equals("*"))
            return true;
        Matcher matcher = TAG.matcher(header);
        while (matcher.find() && matcher.end() > matcher.start())
            if (etag.equals(matcher.group(2)) && !(strong && matcher.group(1) != null))
                return true;
        return false;
    }

    static String format(Instant time) {
        return DATES.get(0).format(time.atOffset(ZoneOffset.UTC));
    }

    private static Instant date(String header) {
        if (header != null)
            for (DateTimeFormatter format : DATES) {
                try {
                    return LocalDateTime.parse(header.strip(), format).toInstant(ZoneOffset.UTC);
                }
                catch (DateTimeParseException e) {
                    continue;
                }
            }
        return null;
    }
}
