package filestore;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The header "Range" of RFC 9110, section 14. */
public final class Ranges {

    /** A part of a file, with its first and last position. */
    public record Range(long first, long last) {

        public long length() {
            return last - first + 1;
        }
    }

    private static final int        MAXIMUM = 10;
    private static final BigInteger LONG    = BigInteger.valueOf(Long.MAX_VALUE);
    private static final Pattern    SPEC    = Pattern.compile("(\\d*)-(\\d*)");

    private Ranges() {
    }

    /** The ranges to send: null for the whole file, and an empty list if none can be satisfied. */
    public static List<Range> parse(String header, long size) {
        int equals = header == null ? -1 : header.indexOf('=');
        if (equals < 0 || !header.substring(0, equals).strip().equalsIgnoreCase("bytes"))
            return null;
        List<Range> ranges = new ArrayList<>();
        int         count  = 0;
        for (String part : header.substring(equals + 1).split(",", -1)) {
            String spec = part.strip();

            /*  RFC 9110, section 5.6.1.2: empty elements of a list are ignored  */
            if (spec.isEmpty())
                continue;
            Matcher matcher = SPEC.matcher(spec);
            if (!matcher.matches() || spec.equals("-") || ++count > MAXIMUM)
                return null;
            if (matcher.group(1).isEmpty()) {
                long suffix = number(matcher.group(2));
                if (suffix > 0 && size > 0)
                    ranges.add(new Range(Math.max(0, size - suffix), size - 1));
            }
            else {
                long first = number(matcher.group(1));
                long last  = matcher.group(2).isEmpty() ? Long.MAX_VALUE : number(matcher.group(2));
                if (last < first)
                    return null;
                if (first < size)
                    ranges.add(new Range(first, Math.min(last, size - 1)));
            }
        }
        if (count == 0)
            return null;
        for (int i = 0; i < ranges.size(); i++)
            for (int j = 0; j < i; j++)
                if (ranges.get(i).first() <= ranges.get(j).last() && ranges.get(j).first() <= ranges.get(i).last())
                    return null;
        return ranges;
    }

    private static long number(String digits) {
        return new BigInteger(digits).min(LONG).longValue();
    }
}
