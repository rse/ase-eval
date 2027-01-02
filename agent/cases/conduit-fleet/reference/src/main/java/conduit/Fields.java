package conduit;

import tools.jackson.databind.JsonNode;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** The fields of a request, which tells a missing one from null, and collects the errors. */
public class Fields {

    private final JsonNode                  data;
    private final Map<String, List<String>> errors = new LinkedHashMap<>();

    public Fields(JsonNode request, String name) {
        data = request.path(name);
    }

    public boolean has(String field) {
        return data.has(field);
    }

    public JsonNode node(String field) {
        return data.path(field);
    }

    /** The text of a field, or null if there is none. */
    public String text(String field) {
        JsonNode value = data.path(field);
        return value.isString() ? value.stringValue() : value.isValueNode() && !value.isNull() ? value.asString() : null;
    }

    public void error(String field, String message) {
        errors.putIfAbsent(field, List.of(message));
    }

    /** Each of the fields needs a text, where a missing one is fine for a change. */
    public void needText(boolean change, String... fields) {
        for (String field : fields)
            if ((has(field) || !change) && (text(field) == null || text(field).isBlank()))
                error(field, "can't be blank");
    }

    public void check() {
        if (!errors.isEmpty())
            throw new ApiException(422, errors);
    }
}
