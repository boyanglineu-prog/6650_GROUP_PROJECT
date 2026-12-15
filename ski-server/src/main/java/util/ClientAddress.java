package util;

import java.util.List;

/**
 * The address a rate limiter charges a request to.
 *
 * Behind the load balancer the connection comes from the balancer, so the client is read from X-Forwarded-For. The caller
 * can put anything into that header; the balancer APPENDS the address it really saw as the LAST entry. So the last entry is
 * the one to trust, never the first (a client that sent "X-Forwarded-For: <random>" on every call would otherwise get a fresh,
 * full bucket each time and never be limited).
 */
public final class ClientAddress {
    private ClientAddress() {
    }

    /** The last X-Forwarded-For entry, else the connection's own address. */
    public static String of(String forwardedFor, String remoteAddr) {
        if (forwardedFor != null) {
            String[] parts = forwardedFor.split(",");
            for (int i = parts.length - 1; i >= 0; i--) {
                String entry = parts[i].trim();
                if (!entry.isEmpty()) {
                    return entry;
                }
            }
        }
        return remoteAddr == null || remoteAddr.isEmpty() ? "unknown" : remoteAddr;
    }

    /** The same for a header that may arrive as several lines: the last line's last entry counts. */
    public static String of(List<String> forwardedForLines, String remoteAddr) {
        if (forwardedForLines != null) {
            for (int i = forwardedForLines.size() - 1; i >= 0; i--) {
                String found = of(forwardedForLines.get(i), null);
                if (!"unknown".equals(found)) {
                    return found;
                }
            }
        }
        return of((String) null, remoteAddr);
    }
}
