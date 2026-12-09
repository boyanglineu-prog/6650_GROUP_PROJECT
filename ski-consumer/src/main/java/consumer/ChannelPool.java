package consumer;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

/**
 * One Connection plus a pool of Channels.
 * A thread borrows a channel, publishes, and returns it, so a channel is used by one thread at a time.
 * If the connection drops, the next borrow rebuilds the connection and the whole pool.
 */
public class ChannelPool {
    private static final int MAX_RECONNECT_ATTEMPTS = 3;
    private static final long BORROW_TIMEOUT_MS = 2_000;
    private static final long RECONNECT_COOLDOWN_MS = 1_000;

    private final ConnectionFactory factory;
    private final int poolSize;

    // replaced together on reconnect and read by many request threads, so every thread must see the latest value
    private volatile Connection connection;
    private volatile BlockingQueue<Channel> pool;
    private long lastReconnectFailureMs; // only touched inside synchronized reconnect()

    // one-time broker setup (declare queues/exchanges); runs after every successful (re)connect
    public interface Setup {
        void run(Channel channel) throws IOException;
    }

    private Setup setup;

    public synchronized void setSetup(Setup setup) {
        this.setup = setup;
    }

    public ChannelPool(String host, int port, String user, String password, int poolSize) {
        this.factory = new ConnectionFactory();
        this.factory.setHost(host);
        this.factory.setPort(port);
        this.factory.setUsername(user);
        this.factory.setPassword(password);
        this.factory.setConnectionTimeout(5_000);
        // we handle reconnecting ourselves, so turn off the library's own recovery
        this.factory.setAutomaticRecoveryEnabled(false);
        this.poolSize = poolSize;
    }

    // create one connection and pre-create all channels
    public synchronized void init() throws IOException, TimeoutException {
        Connection conn = factory.newConnection();
        BlockingQueue<Channel> channelPool = new ArrayBlockingQueue<>(poolSize); // a queue of channels
        try {
            for (int i = 0; i < poolSize; i++) {
                channelPool.add(conn.createChannel());
            }
            // declare queues before anyone can borrow a channel; no other thread sees this pool yet
            if (setup != null) {
                setup.run(channelPool.peek());
            }
        } catch (IOException | RuntimeException e) {
            // RuntimeException covers AlreadyClosedException if the connection drops while we set up
            closeQuietly(conn);
            throw e;
        }

        this.connection = conn; // the object now has a connection, with a pool of channels
        this.pool = channelPool;
    }

    public Channel borrowChannel() throws IOException, TimeoutException, InterruptedException {
        Connection conn = this.connection;
        if (conn == null || !conn.isOpen()) {
            reconnect(conn);
        }

        Channel channel = this.pool.poll(BORROW_TIMEOUT_MS, TimeUnit.MILLISECONDS); // try to pull out a channel
        if (channel == null) {
            throw new TimeoutException("no channel available within " + BORROW_TIMEOUT_MS + " ms");
        }
        if (channel.isOpen()) {
            return channel;
        }

        // else, pull out a channel but the channel is closed, maybe by rabbit
        try {
            // if so, create a new channel
            return connection.createChannel();
        } catch (IOException e) {
            // until succeed
            reconnect(connection);
            throw e;
        }
    }

    public void returnChannel(Channel channel) {
        if (channel == null) {
            return;
        }

        Connection conn = connection;
        if (channel.getConnection() != conn) {
            closeQuietly(channel); // from an old connection, the pool was already rebuilt
            return;
        }

        if (!channel.isOpen()) {
            // the broker closed it (channel-level error): put a fresh one in its place,
            // otherwise the pool would lose a channel for good
            try {
                channel = conn.createChannel();
            } catch (IOException | RuntimeException e) {
                return; // connection is probably down, the next borrow will rebuild the pool
            }
        }

        if (!pool.offer(channel)) {
            closeQuietly(channel); // pool already full
        }
    }

    // rebuild connection + pool; only the first of several waiting threads does the work
    private synchronized void reconnect(Connection seen) throws IOException, TimeoutException {
        Connection current = connection;
        if (current != seen && current != null && current.isOpen()) {
            return; // another thread already reconnected
        }

        // fail fast: if a reconnect just failed, do not let every waiting request repeat the retry cycle
        if (System.currentTimeMillis() - lastReconnectFailureMs < RECONNECT_COOLDOWN_MS) {
            throw new IOException("broker unavailable, reconnect failed recently");
        }
        closeQuietly(current);

        IOException lastIo = null;
        TimeoutException lastTimeout = null;
        for (int attempt = 0; attempt < MAX_RECONNECT_ATTEMPTS; attempt++) {
            try {
                init();
                return;
            } catch (IOException e) {
                lastIo = e;
            } catch (TimeoutException e) {
                lastTimeout = e;
            } catch (RuntimeException e) {
                lastIo = new IOException(e); // e.g. the connection dropped again during setup
            }
            if (attempt < MAX_RECONNECT_ATTEMPTS - 1) { // no point sleeping after the last attempt
                try {
                    Thread.sleep(500L << attempt);
                } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }
        lastReconnectFailureMs = System.currentTimeMillis();
        if (lastIo != null) {
            throw lastIo;
        }
        if (lastTimeout != null) {
            throw lastTimeout;
        }
        throw new IOException("reconnect interrupted");
    }

    public synchronized void close() {
        closeQuietly(connection);
        connection = null;
    }

    // overload here
    private static void closeQuietly(Connection conn) {
        if (conn == null) {
            return;
        }
        try {
            conn.close();
        } catch (Exception ignored) {
            // no need to do anything
        }
    }

    // overload here
    private static void closeQuietly(Channel channel) {
        try {
            if (channel.isOpen()) {
                channel.close();
            }
        } catch (Exception ignored) {
            // no need to do anything
        }
    }
}
