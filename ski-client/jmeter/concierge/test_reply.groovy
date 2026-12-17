// From this directory: java -cp "$JMETER_HOME/lib/*:$JMETER_HOME/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$JMETER_HOME"
import groovy.json.JsonOutput
import org.apache.jmeter.samplers.SampleResult
import org.apache.jmeter.threads.JMeterVariables
import org.apache.jmeter.util.JMeterUtils

JMeterUtils.setJMeterHome(args[0])
JMeterUtils.loadJMeterProperties(args[0] + '/bin/jmeter.properties')
def shell = new GroovyShell()
def processor = shell.parse(new File('concierge_reply.groovy'))
def check = { Map fields, boolean valid ->
    def variables = new JMeterVariables()
    variables.put('rid', 'question-1')
    def sample = new SampleResult()
    sample.setResponseData(JsonOutput.toJson([requestId: 'question-1', event: 'answer', code: 200] + fields), 'UTF-8')
    processor.binding = new Binding([vars: variables, prev: sample, props: new Properties()])
    processor.run()
    assert sample.successful == valid : fields
    assert variables.get('c_event') == (valid ? 'answer' : 'unexpected') : fields
}
check([answer: '20 runs'], true)
check([answer: '20 runs (cached)', degraded: true], true)
[[:], [answer: null], [answer: '  '], [answer: 123], [answer: '20 runs', code: 502]].each { check(it, false) }
def ids = { Map fields ->
    def variables = new JMeterVariables()
    variables.put('rid', 'question-1')
    variables.put('c_convid', 'the one before')
    def sample = new SampleResult()
    sample.setResponseData(JsonOutput.toJson([requestId: 'question-1', event: 'answer', code: 200, answer: 'x', jobId: 'j1'] + fields), 'UTF-8')
    processor.binding = new Binding([vars: variables, prev: sample, props: new Properties()])
    processor.run()
    return [variables.get('c_jobid'), variables.get('c_convid')]
}
assert ids([conversationId: 'c1']) == ['j1', 'c1']
assert ids([conversationId: null]) == ['j1', '']   // a recap has none: not the earlier question's id
println 'PASS: the job id and the conversation id are recorded'
println 'PASS: normal and degraded text accepted; five malformed answers rejected'
