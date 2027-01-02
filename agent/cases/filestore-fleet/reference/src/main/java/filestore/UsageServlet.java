package filestore;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.sql.SQLException;

/** Tells a client its usage. */
@WebServlet("/usage")
public class UsageServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws IOException {
        String client = (String) request.getAttribute("client");
        try {
            Database.Usage usage = Database.usage(client);
            response.setContentType("application/json");
            response.setCharacterEncoding("UTF-8");
            response.getWriter().print("{\"client\":" + quoted(client) + ",\"requests\":" + usage.requests() + ",\"bytes\":" + usage.bytes() + "}");
        }
        catch (SQLException e) {
            log("no access to the database", e);
            response.sendError(503);
        }
    }

    static String quoted(String text) {
        StringBuilder json = new StringBuilder("\"");
        for (char c : text.toCharArray()) {
            if (c == '"' || c == '\\')
                json.append('\\').append(c);
            else if (c < ' ')
                json.append(String.format("\\u%04x", (int) c));
            else
                json.append(c);
        }
        return json.append('"').toString();
    }
}
