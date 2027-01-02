package conduit;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jose.crypto.MACVerifier;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.text.ParseException;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;

/** The tokens, whose subject is the id of the user. */
@Component
public class Tokens {

    private static final Duration VALID = Duration.ofHours(24);

    private final byte[]          secret;
    private final UserRepository  users;

    public Tokens(@Value("${conduit.jwt.secret}") String secret, UserRepository users) {
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        this.users  = users;
    }

    public String create(long user) {
        try {
            Instant   now   = Instant.now();
            SignedJWT token = new SignedJWT(new JWSHeader(JWSAlgorithm.HS256), new JWTClaimsSet.Builder().subject(String.valueOf(user))
                .issueTime(Date.from(now)).expirationTime(Date.from(now.plus(VALID))).build());
            token.sign(new MACSigner(secret));
            return token.serialize();
        }
        catch (JOSEException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The user of a request which needs one. */
    public User need(HttpServletRequest request) {
        User user = find(request);
        if (user == null)
            throw new ApiException(401, "token", "is missing");
        return user;
    }

    /** The user of a request, or null without a token. */
    public User find(HttpServletRequest request) {
        String header = request.getHeader("Authorization");
        if (header == null)
            return null;
        try {
            if (header.startsWith("Token ")) {
                SignedJWT token = SignedJWT.parse(header.substring(6).strip());
                Date      end   = token.getJWTClaimsSet().getExpirationTime();
                if (token.getHeader().getAlgorithm().equals(JWSAlgorithm.HS256) && token.verify(new MACVerifier(secret)) && end != null && end.after(new Date())) {
                    User user = users.byId(Long.parseLong(token.getJWTClaimsSet().getSubject()));
                    if (user != null)
                        return user;
                }
            }
        }
        catch (ParseException | JOSEException | NumberFormatException e) {
            /*  answered below  */
        }
        throw new ApiException(401, "token", "is invalid");
    }
}
