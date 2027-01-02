package shop;

import org.springframework.http.HttpStatus;

import java.util.List;

/** A request which is answered by a problem detail with a code. */
public class ShopException extends RuntimeException {

    private final HttpStatus   status;
    private final String       code;
    private final List<String> skus;

    public ShopException(HttpStatus status, String code, String message) {
        this(status, code, message, null);
    }

    public ShopException(HttpStatus status, String code, String message, List<String> skus) {
        super(message);
        this.status = status;
        this.code   = code;
        this.skus   = skus;
    }

    public HttpStatus status() {
        return status;
    }

    public String code() {
        return code;
    }

    public List<String> skus() {
        return skus;
    }
}
