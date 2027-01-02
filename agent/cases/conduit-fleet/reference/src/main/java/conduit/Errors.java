package conduit;

import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.List;
import java.util.Map;

@RestControllerAdvice
public class Errors {

    @ExceptionHandler
    ResponseEntity<Object> api(ApiException e) {
        return ResponseEntity.status(e.status()).body(Map.of("errors", e.errors()));
    }

    @ExceptionHandler
    ResponseEntity<Object> unreadable(HttpMessageNotReadableException e) {
        return ResponseEntity.status(400).body(Map.of("errors", Map.of("body", List.of("is invalid"))));
    }
}
