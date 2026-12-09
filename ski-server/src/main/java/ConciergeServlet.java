import com.google.gson.Gson;
import model.ResponseMsg;
import util.ConciergeService;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;
import java.util.Map;

/**
 * Read-only HTTP side of the SkiTrak Concierge. Questions are asked only over the WebSocket (ConciergeSocket, /concierge-ws);
 * there is no POST /concierge. This servlet starts and stops ConciergeService (the socket uses it too) and serves:
 *
 *   GET /concierge/{jobId}   the job row (status queued / running / done / failed), e.g. to read a late answer after a "timeout" event
 *   GET /concierge/status    queue depth and the waiter's counters
 */
public class ConciergeServlet extends HttpServlet {
    private final Gson gson = new Gson();

    @Override
    public void init() throws ServletException {
        ConciergeService.start();
    }

    @Override
    public void destroy() {
        ConciergeService.stop();
    }

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");
        ConciergeService svc = ConciergeService.get();
        String path = req.getPathInfo();
        if (svc == null) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        if (path != null && path.equals("/status")) {
            send(res, 200, svc.status());
            return;
        }
        if (!svc.ready()) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        if (path == null || path.length() < 2 || path.indexOf('/', 1) >= 0) {
            send(res, 404, new ResponseMsg("GET /concierge/{jobId}"));
            return;
        }
        try {
            Map<String, Object> job = svc.store().get(path.substring(1));
            if (job == null) {
                send(res, 404, new ResponseMsg("no such job"));
                return;
            }
            send(res, 200, job);
        } catch (SQLException e) {
            res.setHeader("Retry-After", "2");
            send(res, 503, new ResponseMsg("database unavailable"));
        }
    }

    private void send(HttpServletResponse res, int status, Object body) throws IOException {
        res.setStatus(status);
        res.getWriter().write(gson.toJson(body));
    }
}
