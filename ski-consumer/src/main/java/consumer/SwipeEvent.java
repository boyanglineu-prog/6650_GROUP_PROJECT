package consumer;

/** One message from a resort queue. Gson fills the fields by name; the format is fixed by the producer. */
public class SwipeEvent {
    String eventId;
    String resortID;
    String dayID;
    String skierID;
    String liftID;
    int vertical;
    int time;
    String timestamp;
    String serverId;

    /** false if a field the aggregation needs is missing, so the message is treated as malformed */
    boolean isValid() {
        return eventId != null && resortID != null && dayID != null && skierID != null && vertical > 0;
    }
}
