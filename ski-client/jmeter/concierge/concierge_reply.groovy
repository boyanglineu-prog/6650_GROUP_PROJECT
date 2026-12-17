// JSR223 PostProcessor of the question samplers (concierge.jmx and post_checks.jmx). Its response is the FINAL reply to the question: the
// "queued" reply was discarded by the sampler's text frame filter, so the sample's time runs from sending the question to
// this reply. Records the outcome in variables that go into the results file (JMeter property sample_variables):
//   c_event     answer | timeout | failed | error (refused) | no-reply (no final reply in time, or the connection broke)
//               | wrong-reply (the reply carries another requestId)
//   c_code      the reply's code (200, 504, 502, 400, 429, 503), or empty
//   c_degraded  true/false for an answer
//   c_jobid     the job id (the key of the job row in PostgreSQL)
//   c_convid    the conversation's id, given by the server (a follow-up question sends it back); empty for a recap
// The sample is successful only for an answer; its response code is the reply's code (or the event when there is none).
import groovy.json.JsonSlurper

String rid = vars.get("rid")
props.get('open_q')?.decrementAndGet()   // this question has its final reply (or none will come)
['event', 'code', 'degraded', 'jobid', 'convid'].each { vars.put('c_' + it, '') }

void outcome(String event, String code, boolean ok, String message) {
    vars.put('c_event', event)
    vars.put('c_code', code ?: '')
    prev.setResponseCode(code ?: event)
    prev.setSuccessful(ok)
    prev.setResponseMessage(message)
}

String text = prev.getResponseDataAsString()
Map m = null
if (text) {
    try {
        def parsed = new JsonSlurper().parseText(text)
        m = parsed instanceof Map ? parsed : null
    } catch (Exception ignored) {
        m = null
    }
}
if (m == null) {
    // read timeout, a closed connection, or not JSON: open a new connection before the next question
    vars.put('ws_ok', 'false')
    outcome('no-reply', null, false, 'NO FINAL REPLY: ' + (prev.getResponseMessage() ?: '') + (text ? ' ' + text.take(200) : ''))
    return
}
if (m.requestId != rid) {
    // a late reply to an earlier question on this connection: start again on a new connection
    vars.put('ws_ok', 'false')
    outcome('wrong-reply', m.code?.toString(), false, 'WRONG REPLY: requestId ' + m.requestId + ', expected ' + rid)
    return
}
String event = m.event?.toString()
String code = m.code?.toString()
vars.put('c_jobid', m.jobId?.toString() ?: '')
vars.put('c_convid', m.conversationId?.toString() ?: '')
switch (event) {
    case 'answer':
        if (code != '200' || !(m.answer instanceof String) || m.answer.trim().isEmpty()) {
            outcome('unexpected', code, false, 'INVALID ANSWER: expected code 200 and nonblank answer text')
            break
        }
        boolean degraded = m.degraded == true
        vars.put('c_degraded', degraded.toString())
        outcome('answer', code, true, degraded ? 'answer, degraded: ' + (m.fallbackReason ?: '') : 'answer')
        break
    case 'timeout':
        outcome('timeout', code, false, 'TIMEOUT: ' + (m.error ?: m.message ?: ''))
        break
    case 'failed':
        outcome('failed', code, false, 'FAILED: ' + (m.error ?: m.message ?: ''))
        break
    case 'error':
        outcome('error', code, false, 'REFUSED: ' + (m.message ?: ''))
        break
    default:
        outcome('unexpected', code, false, 'UNEXPECTED REPLY: ' + text.take(200))
}
