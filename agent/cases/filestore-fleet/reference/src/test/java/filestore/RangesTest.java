package filestore;

import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class RangesTest {

    @Test
    void ranges() {
        assertEquals(List.of(new Ranges.Range(0, 4)), Ranges.parse("bytes=0-4", 10));
        assertEquals(List.of(new Ranges.Range(7, 9), new Ranges.Range(0, 0)), Ranges.parse("bytes=-3, 0-0", 10));
        assertEquals(List.of(), Ranges.parse("bytes=10-", 10));
        assertNull(Ranges.parse("bytes=4-2", 10));
        assertNull(Ranges.parse("bytes=0-4,4-5", 10));
    }

    @Test
    void preconditions() {
        Instant now = Instant.ofEpochSecond(1_700_000_000);
        assertEquals(412, Preconditions.evaluate(Map.of("If-Match", "W/\"a\"")::get, true, "\"a\"", now));
        assertEquals(304, Preconditions.evaluate(Map.of("If-None-Match", "\"b\", W/\"a\"")::get, true, "\"a\"", now));
        assertEquals(0, Preconditions.evaluate(Map.of("If-None-Match", "*")::get, false, null, null));
    }
}
