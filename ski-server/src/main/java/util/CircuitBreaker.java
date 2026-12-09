package util;

import java.sql.SQLException;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Circuit breaker for the database reads of one Tomcat node.
 *
 * CLOSED: calls go through. After `threshold` failures in a row it opens.
 * OPEN: calls fail at once (no waiting for the 3 s connection timeout) until `cooldownMs` has passed.
 * HALF_OPEN: one trial call is let through; success closes the breaker, failure opens it again.
 */
public class CircuitBreaker {
    public enum State { CLOSED, OPEN, HALF_OPEN }

    /** Thrown instead of touching the database while the breaker is open. */
    public static class OpenException extends SQLException {
        public OpenException() {
            super("circuit breaker open: database reads are suspended");
        }
    }

    private final int threshold;
    private final long cooldownMs;

    private State state = State.CLOSED;   // guarded by this
    private int failuresInARow;           // guarded by this
    private long reopenAtMs;              // guarded by this
    private boolean trialRunning;         // guarded by this
    private final AtomicLong opens = new AtomicLong();
    private final AtomicLong rejected = new AtomicLong();

    public CircuitBreaker(int threshold, long cooldownMs) {
        this.threshold = threshold;
        this.cooldownMs = cooldownMs;
    }

    /** Call before using the database. Throws OpenException if the call must not go through. */
    public synchronized void beforeCall() throws OpenException {
        if (state == State.OPEN) {
            if (System.currentTimeMillis() < reopenAtMs) {
                rejected.incrementAndGet();
                throw new OpenException();
            }
            state = State.HALF_OPEN; // cooldown over: this call is the trial
            trialRunning = true;
            return;
        }
        if (state == State.HALF_OPEN) {
            if (trialRunning) { // only one trial at a time, the others still fail fast
                rejected.incrementAndGet();
                throw new OpenException();
            }
            trialRunning = true;
        }
    }

    public synchronized void onSuccess() {
        failuresInARow = 0;
        trialRunning = false;
        state = State.CLOSED;
    }

    public synchronized void onFailure() {
        failuresInARow++;
        trialRunning = false;
        if (state == State.HALF_OPEN || failuresInARow >= threshold) {
            if (state != State.OPEN) {
                opens.incrementAndGet();
            }
            state = State.OPEN;
            reopenAtMs = System.currentTimeMillis() + cooldownMs;
        }
    }

    public synchronized State getState() {
        return state;
    }

    public long getOpens() {
        return opens.get();
    }

    public long getRejected() {
        return rejected.get();
    }
}
