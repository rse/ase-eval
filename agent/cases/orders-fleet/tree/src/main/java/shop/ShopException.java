package shop;

import org.springframework.http.HttpStatus;

/** A request which is answered by a problem detail with a code. */
public class ShopException extends RuntimeException {

    private final HttpStatus status;
    private final String     code;

    public ShopException(HttpStatus status, String code, String message) {
        super(message);
        this.status = status;
        this.code   = code;
    }

    public HttpStatus status() {
        return status;
    }

    public String code() {
        return code;
    }
}
