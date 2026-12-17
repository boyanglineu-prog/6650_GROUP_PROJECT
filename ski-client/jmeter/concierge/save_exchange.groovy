// JSR223 PostProcessor of post_checks.jmx: saves one message and its final reply, word for word, as
// <outdir>/post/<sample label>.json: {"request": ..., "reply": ... (null if none came), "elapsed_ms": ...}
import groovy.json.JsonOutput
import groovy.json.JsonSlurper

def reply = null
try {
    reply = new JsonSlurper().parseText(prev.getResponseDataAsString())
} catch (Exception ignored) {
    // no final reply, or not JSON
}
new File(props.get('outdir') as String, 'post/' + prev.getSampleLabel() + '.json').setText(
    JsonOutput.toJson([request: new JsonSlurper().parseText(vars.get('message')), reply: reply, elapsed_ms: prev.getTime()]), 'UTF-8')
