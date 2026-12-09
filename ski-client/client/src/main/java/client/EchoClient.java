package client;

import javax.websocket.ClientEndpoint;
import javax.websocket.ContainerProvider;
import javax.websocket.OnMessage;
import javax.websocket.Session;
import javax.websocket.WebSocketContainer;
import java.net.URI;
import java.util.concurrent.CountDownLatch;

@ClientEndpoint
public class EchoClient {

    private final CountDownLatch responsesRemaining;

    public EchoClient(CountDownLatch latch) {
        this.responsesRemaining = latch;
    }

    @OnMessage
    public void onMessage(String message) {
        responsesRemaining.countDown();   // one echo received
    }

    public static void main(String[] args) throws Exception {
        int numThreads = 32;
        int messagesPerThread = 100;
        CountDownLatch threadsDone = new CountDownLatch(numThreads);
        long start = System.currentTimeMillis();

        for (int t = 0; t < numThreads; t++) {
            new Thread(() -> {
                try {
                    WebSocketContainer container = ContainerProvider.getWebSocketContainer();
                    CountDownLatch echoes = new CountDownLatch(messagesPerThread);
                    Session session = container.connectToServer(
                            new EchoClient(echoes),
                            URI.create(Endpoints.echoWsUrl()));

                    for (int i = 0; i < messagesPerThread; i++) {
                        session.getBasicRemote().sendText("t-msg-" + i);
                    }
                    echoes.await();
                    session.close();
                } catch (Exception e) {
                    e.printStackTrace();
                } finally {
                    threadsDone.countDown();
                }
            }).start();
        }

        threadsDone.await();
        long elapsed = System.currentTimeMillis() - start;
        int total = numThreads * messagesPerThread;
        System.out.println(total + " messages across " + numThreads +
                " connections in " + elapsed + " ms (" +
                (total * 1000L / elapsed) + " msg/s)");
    }
}