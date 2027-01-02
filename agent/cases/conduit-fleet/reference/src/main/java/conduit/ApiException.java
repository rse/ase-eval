package conduit;

import java.util.List;
import java.util.Map;

/** A request which is answered by an error. */
public class ApiException extends RuntimeException {

    private final int                       status;
    private final Map<String, List<String>> errors;

    public ApiException(int status, Map<String, List<String>> errors) {
        super(errors.toString());
        this.status = status;
        this.errors = errors;
    }

    public ApiException(int status, String field, String message) {
        this(status, Map.of(field, List.of(message)));
    }

    public int status() {
        return status;
    }

    public Map<String, List<String>> errors() {
        return errors;
    }
}
