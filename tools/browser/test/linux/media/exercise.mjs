import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { setTimeout as pause } from 'node:timers/promises';

assert.equal(process.platform, 'linux');
assert.equal(import.meta.url, 'file:///lab/exercise.mjs');

class Agent {
  constructor(name) {
    this.child = spawn(process.execPath, ['/lab/src/mcp-server.js', '--agent', name], { stdio: ['pipe', 'pipe', 'inherit'] });
    this.lines = createInterface({ input: this.child.stdout })[Symbol.asyncIterator]();
    this.id = 0;
  }

  write(message) {
    this.child.stdin.write(JSON.stringify({ jsonrpc: '2.0', ...message }) + '\n');
  }

  async request(method, params) {
    const id = ++this.id;
    this.write({ id, method, params });
    const line = await this.lines.next();
    const reply = JSON.parse(line.value);
    assert.equal(reply.id, id);
    assert.equal(reply.error, undefined);
    return reply.result;
  }

  async call(name, args = {}, refused = false) {
    const result = await this.request('tools/call', { name, arguments: args });
    const text = result.content[0].text;
    if (Boolean(result.isError) !== refused) throw Error(name + ': ' + (result.isError ? text : 'unexpected success'));
    return text;
  }

  async connect() {
    await this.request('initialize', { protocolVersion: '2025-11-25', clientInfo: { name: 'guest', version: '1' }, capabilities: {} });
    this.write({ method: 'notifications/initialized' });
    const { tools } = await this.request('tools/list', {});
    assert.deepEqual(tools.map(tool => tool.name).sort(), ['click','close_tab','download','find','hidden','history','json','open','press','read','request_access','screenshot','scroll','select','snapshot','tabs','type','upload','wait']);
    assert.deepEqual(JSON.parse(await this.call('tabs')), []);
  }

  async open(path = '/') {
    return JSON.parse(await this.call('open', { url: 'https://alpha.test' + path })).tabId;
  }
}

const agents = ['Codex','Claude Code','Antigravity'].map(name => new Agent(name));
const [a,b,c] = agents;
let tabId, other, third;
const command = (name, args = {}, refused) => a.call(name, { tabId, ...args }, refused);
const snapshot = async () => JSON.parse(await command('snapshot'));
const find = async name => JSON.parse(await command('find', { name }))[0];
async function act(name, args) {
  await command(name, args);
  await pause(1100);
}
async function run(step) {
  if (step === 'init') {
    for (const agent of agents) await agent.connect();
    console.log('Block beta.test in the extension before navigation. Block alpha.test only before denied.');
  } else if (step === 'open') {
    for (const agent of agents) assert.deepEqual(JSON.parse(await agent.call('tabs')), []);
    [tabId, other, third] = await Promise.all(agents.map(agent => agent.open()));
    console.log('Tabs', tabId, other, third);
    await pause(1400);
    for (const [i,agent] of agents.entries()) {
      const own = [tabId, other, third][i];
      const [entry] = JSON.parse(await agent.call('tabs'));
      assert.equal(entry.tabId, own);
      assert.equal(entry.url, 'https://alpha.test/');
      assert.equal(entry.title, 'Synthetic browser fixture');
      assert.match(await agent.call('read', {tabId:own}), /VISIBLE_MARKER_ALPHA/);
      assert.match(await agent.call('read', {tabId:[other,third,tabId][i]}, true), /Not a session tab/);
    }
  } else if (step === 'repeat') {
    for (let i = 0; i < 8; i++) {
      const id = await a.open('/fixed');
      await pause(1200);
      assert.ok(JSON.parse(await a.call('tabs')).some(tab => tab.tabId === id));
      assert.match(await a.call('read', {tabId:id}), /Visible fixed/);
      await a.call('close_tab', {tabId:id});
    }
  } else if (step === 'dom') {
    const page = await command('read');
    const metadata = JSON.parse(page.split('\n')[0]);
    assert.equal(metadata.url, 'https://alpha.test/');
    assert.equal(metadata.title, 'Synthetic browser fixture');
    assert.match(page,/Embedded JSON: 2/);
    assert.doesNotMatch(page,/HIDDEN_MARKER|HTTPONLY|EMBEDDED_MARKER|SYNTHETIC_SECRET|FETCHED_JSON/);
    assert.match(await command('json',{index:99},true), /Select one unique/);
    const controls = await snapshot();
    const target = name => controls.find(item => item.name === name).selector;
    assert.doesNotMatch(JSON.stringify(controls), /PRIVATE_FIELD/);
    assert.equal((await find('Draft')).state.value, 'Existing draft');
    assert.equal((await find('Next page')).href, 'https://alpha.test/next');
    assert.ok(target('Design tokens'));
    await act('type', {selector:target('Quantity'), text:'42'});
    assert.equal((await find('Quantity')).state.value, '42');
    await act('type', {selector:target('Editor'), text:'Updated draft'});
    assert.equal((await find('Editor')).state.value, 'Updated draft');
    await act('click',{selector:target('Insert row')});
    assert.match(await command('click',{selector:target('Second')}, true), /Target changed/);
    await pause(1100);
    await act('click',{selector:(await find('Second')).selector});
    assert.match(await command('read',{selector:'#status'}),/Second/);
    await act('type',{selector:(await find('Test input')).selector,text:'sample'});
    await act('click',{selector:(await find('Submit')).selector});
    assert.equal(await command('wait',{text:'FORM_SUBMITTED'}),'Found');
    const check = await find('Flag item');
    assert.equal(check.state.checked,false);
    await act('click',{selector:check.selector});
    assert.equal((await find('Flag item')).state.checked,true);
    await act('select',{selector:(await find('Colour')).selector,value:'Blue'});
    assert.match(await command('read',{selector:'#status'}),/\bb\b/);
    const scroll = JSON.parse(await command('scroll',{selector:'#box',direction:'down',pixels:100}));
    assert.deepEqual(scroll, { top:100, delta:100 });
    assert.equal(await command('wait',{text:'Scrolled'}),'Found');
    await command('click',{selector:'#long'});
    assert.match(await command('click',{selector:'#update'},true),/Wait for the page/);
    assert.match(await command('read',{selector:'#status'}),/Finished/);
  } else if (step === 'navigation') {
    await act('click',{selector:(await find('Next page')).selector});
    assert.match(await command('read'),/Ready/);
    const fixed = await a.open('/fixed');
    await pause(1300);
    assert.match(await a.call('read',{tabId:fixed}),/Visible fixed/);
    await a.call('close_tab',{tabId:fixed});
    await a.call('open',{url:'https://beta.test/'},true);
    await b.call('open',{url:'https://sub.beta.test/'},true);
    const lost = await a.open('/bounce');
    await pause(1600);
    assert.match(await a.call('read',{tabId:lost},true),/Not a session tab|access ended/);
    assert.equal(JSON.parse(await a.call('tabs')).length,1);
  } else if (step === 'cancel') {
    const id = ++a.id;
    a.write({ id, method:'tools/call', params:{name:'wait',arguments:{tabId,text:'absent_marker',timeoutMs:9500}} });
    await pause(300);
    a.write({method:'notifications/cancelled',params:{requestId:id}});
    await pause(150);
    assert.match(await command('read'),/VISIBLE_MARKER_ALPHA/);
    await pause(9900);
    assert.match(await command('read'),/VISIBLE_MARKER_ALPHA/);
  } else if (step === 'denied') {
    for (const [i,agent] of agents.entries()) {
      assert.deepEqual(JSON.parse(await agent.call('tabs')), []);
      await agent.call('read',{tabId:[tabId,other,third][i]},true);
      await agent.call('open',{url:'https://alpha.test/'},true);
    }
  } else if (step === 'stop') {
    await b.call('read',{tabId:other},true);
    await c.call('read',{tabId:third},true);
  } else throw Error('Unknown step');
}
const commands = createInterface({input:process.stdin});
for await (const line of commands) {
  if (line === 'quit') break;
  try {
    await run(line);
    console.log('PASS', line);
  } catch (error) {
    console.log('FAIL', line, error.message.slice(0,180), error.stack.split('\n').find(l=>l.includes('exercise.mjs')));
  }
}
for (const agent of agents) agent.child.stdin.end();
commands.close();
