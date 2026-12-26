"""Self-contained, offline-friendly LapCast product dashboard."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#10151d">
  <title>LapCast | Race Pace Studio</title>
  <meta name="description" content="LapCast: import an OpenF1 session, forecast p10/p50/p90 lap pace, and compare pit-window scenarios under explicit assumptions.">
  <link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%2310151d'/%3E%3Cpath d='M14 42 L26 22 L34 34 L42 26 L50 42' stroke='%23ff2d3f' stroke-width='5' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
  <style>
    :root{color-scheme:dark;--bg:#0b1017;--panel:#121a24;--panel2:#17212d;--line:#263443;--text:#edf3f8;--muted:#9baaba;--red:#ff554d;--red2:#ff806c;--lime:#b7ef77;--amber:#ffd17c;--blue:#75c8ff;--shadow:0 18px 50px #0005}
    *{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 82% -10%,#263346 0,transparent 38%),var(--bg);color:var(--text);font:15px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
    button,input,select,textarea{font:inherit}button{cursor:pointer}.shell{max-width:1400px;margin:auto;padding:24px clamp(16px,3vw,42px) 42px}
    header{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:8px 0 24px;border-bottom:1px solid var(--line)}.brand{display:flex;align-items:center;gap:12px}.mark{width:42px;height:42px;border-radius:13px;background:linear-gradient(135deg,var(--red),#ff9a69);display:grid;place-items:center;color:#1a1010;font-size:21px;font-weight:950;box-shadow:0 8px 22px #ff554d38}.brand strong{display:block;font-size:18px;letter-spacing:.04em}.brand small{color:var(--muted);letter-spacing:.14em;text-transform:uppercase;font-size:10px}.health{display:flex;align-items:center;gap:9px;border:1px solid var(--line);background:#111923;border-radius:999px;padding:8px 13px;color:var(--muted);font-size:12px}.dot{width:8px;height:8px;background:var(--amber);border-radius:50%;box-shadow:0 0 10px currentColor}.dot.ready{background:var(--lime)}.dot.bad{background:var(--red)}
    .hero{padding:34px 0 26px;display:flex;justify-content:space-between;align-items:flex-end;gap:20px}.eyebrow{color:var(--red2);text-transform:uppercase;letter-spacing:.18em;font-size:11px;font-weight:800}.hero h1{font-size:clamp(30px,4vw,47px);line-height:1.05;letter-spacing:-.045em;margin:8px 0 10px}.hero p{color:var(--muted);max-width:700px;margin:0}.badge{white-space:nowrap;border:1px solid #63423d;background:#281d1d;color:#ffc4b8;border-radius:8px;padding:8px 11px;font-size:11px;font-weight:750;letter-spacing:.08em;text-transform:uppercase}
    .notice{border:1px solid #54472f;background:#211e18;color:#e5d2a7;border-radius:12px;padding:12px 15px;font-size:12px;margin:0 0 20px}.notice b{color:#ffe1a1}.layout{display:grid;grid-template-columns:minmax(300px,390px) minmax(0,1fr);gap:20px;align-items:start}.panel{border:1px solid var(--line);background:linear-gradient(155deg,#151e29,#111821);border-radius:17px;box-shadow:var(--shadow);overflow:hidden}.panel-head{padding:17px 19px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:12px}.panel-head h2{font-size:14px;margin:0;letter-spacing:.01em}.step{color:var(--red2);font-size:10px;font-weight:850;letter-spacing:.14em;text-transform:uppercase}.panel-body{padding:18px 19px}.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:13px}.field{min-width:0}.field.full{grid-column:1/-1}.field label{display:block;font-size:11px;color:#bdc9d5;font-weight:700;margin-bottom:6px}.field input,.field select,.field textarea{width:100%;background:#0c131b;color:var(--text);border:1px solid #2c3948;border-radius:9px;padding:10px 11px;outline:none;transition:.18s}.field input:focus,.field select:focus,.field textarea:focus{border-color:#f47768;box-shadow:0 0 0 3px #ff554d1c}.field textarea{resize:vertical;min-height:84px;line-height:1.55}.hint{font-size:10px;color:#8493a3;margin-top:5px}.import-box{padding:13px;background:#0d151e;border:1px solid #2b3a48;border-radius:12px;margin-bottom:18px}.import-title{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11px;font-weight:800;margin-bottom:4px}.import-title span{color:#8dbbdb;font-size:9px;letter-spacing:.1em;text-transform:uppercase}.import-copy{font-size:10px;color:#8797a6;margin:0 0 10px}.import-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px}.import-grid .field label{font-size:10px}.import-grid .field input,.import-grid .field select{padding:8px;font-size:11px}.import-row{display:flex;gap:8px;margin-top:10px;align-items:center}.import-row .btn{padding:9px 10px;font-size:10px}.import-status{min-height:16px;margin-top:8px;color:#9eacba;font-size:10px}.import-status.good{color:#c5ed9d}.import-status.error{color:#ff958a}.checkline{display:flex;align-items:center;gap:6px;color:#9aaaba;font-size:10px;margin-top:7px}.checkline input{accent-color:#ff7666}.button-row{display:flex;gap:9px;margin-top:17px}.btn{border:0;border-radius:9px;padding:11px 15px;font-weight:800;font-size:12px;transition:.16s}.btn-primary{background:linear-gradient(135deg,var(--red),#ff806c);color:#210d0a;flex:1;box-shadow:0 8px 20px #ff554d20}.btn-primary:hover{filter:brightness(1.08);transform:translateY(-1px)}.btn-secondary{background:#1c2835;color:#dce7f0;border:1px solid #304052}.btn:disabled{opacity:.55;cursor:wait;transform:none}.link-btn{background:none;border:0;color:#9dcfff;font-size:11px;padding:4px}.section-label{font-size:10px;font-weight:850;color:#8192a4;letter-spacing:.15em;text-transform:uppercase;margin:21px 0 10px}.subgrid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.right-stack{display:grid;gap:20px}.empty{min-height:285px;display:grid;place-items:center;text-align:center;padding:28px;color:var(--muted)}.empty-icon{width:58px;height:58px;margin:0 auto 12px;border:1px solid #344354;border-radius:18px;display:grid;place-items:center;color:#ff8a76;font-size:24px;background:#17212c}.empty h3{color:#e5edf5;font-size:16px;margin:0 0 5px}.empty p{max-width:340px;margin:0;font-size:12px}
    .results{padding:18px}.result-top{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px}.result-top h2{font-size:15px;margin:0}.model-pill{color:var(--muted);font-size:10px;border:1px solid var(--line);border-radius:999px;padding:6px 9px}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.metric{background:#0c131b;border:1px solid #263442;border-radius:12px;padding:13px}.metric .label{color:#94a3b2;font-size:10px;font-weight:750;text-transform:uppercase;letter-spacing:.09em}.metric strong{display:block;font-size:24px;letter-spacing:-.04em;margin:5px 0 1px}.metric small{color:#8392a1;font-size:10px}.metric.primary{border-color:#653b38;background:linear-gradient(140deg,#271a1b,#13171d)}.metric.primary strong{color:#ff8977}.chart-wrap{margin-top:15px;background:#0c131b;border:1px solid #263442;border-radius:12px;padding:13px 14px 8px}.chart-title{display:flex;justify-content:space-between;color:#b9c6d3;font-size:11px;font-weight:750}.legend{display:flex;gap:13px;color:#93a2b0;font-size:10px}.legend span{display:flex;align-items:center;gap:5px}.swatch{width:9px;height:9px;border-radius:3px;background:#ff715f}.swatch.band{background:#ff715f55;border:1px solid #ff715f}.chart{width:100%;height:210px;display:block;overflow:visible}.forecast-table{width:100%;border-collapse:collapse;margin-top:14px;font-size:11px}.forecast-table th{text-align:right;color:#8e9eae;font-weight:700;padding:8px 7px;border-bottom:1px solid var(--line)}.forecast-table th:first-child,.forecast-table td:first-child{text-align:left}.forecast-table td{text-align:right;padding:9px 7px;border-bottom:1px solid #1c2833;color:#dbe4ec;font-variant-numeric:tabular-nums}.forecast-table tr:last-child td{border-bottom:0}.forecast-table .median{color:#ff9a88;font-weight:800}
    .strategy-panel .panel-body{padding:17px 19px}.strategy-intro{font-size:11px;color:var(--muted);margin:0 0 13px}.strategy-controls{display:grid;grid-template-columns:repeat(4,minmax(105px,1fr));gap:10px}.strategy-controls .field input,.strategy-controls .field select{padding:9px}.strategy-actions{display:flex;align-items:center;gap:12px;margin:14px 0 4px}.strategy-actions .btn{min-width:160px}.micro-note{font-size:10px;color:#8190a0}.strategy-output{margin-top:13px}.decision{padding:13px 15px;border:1px solid #455a37;background:#19241a;border-radius:11px;margin-bottom:12px}.decision small{color:#a6c38d;text-transform:uppercase;font-size:9px;font-weight:850;letter-spacing:.15em}.decision strong{display:block;color:#d4f4b0;font-size:18px;margin-top:2px}.scenario-table{width:100%;border-collapse:collapse;font-size:11px}.scenario-table th{text-align:right;padding:8px;color:#8f9dad;border-bottom:1px solid var(--line);font-weight:700}.scenario-table th:first-child,.scenario-table td:first-child{text-align:left}.scenario-table td{text-align:right;padding:9px 8px;border-bottom:1px solid #1c2833;color:#cad5df;font-variant-numeric:tabular-nums}.scenario-table .best td{background:#1c281c;color:#e0f8c8}.scenario-table .best td:first-child{border-left:2px solid var(--lime)}.assumption-note{margin-top:11px;color:#a9a18e;background:#211f19;border-radius:8px;padding:9px 11px;font-size:10px}.toast{position:fixed;right:22px;bottom:22px;z-index:5;max-width:min(420px,calc(100vw - 32px));padding:13px 16px;border-radius:10px;border:1px solid #583b38;background:#241a1c;color:#ffd5cf;box-shadow:var(--shadow);font-size:12px;display:none}.toast.show{display:block}.footer{display:flex;justify-content:space-between;gap:12px;color:#758494;font-size:10px;margin-top:19px;padding:0 3px}.footer a{color:#9dcfff;text-decoration:none}.footer a:hover{text-decoration:underline}
    @media(max-width:980px){.layout{grid-template-columns:1fr}.right-stack{grid-template-columns:1fr}.strategy-controls{grid-template-columns:repeat(2,1fr)}}@media(max-width:580px){.shell{padding:15px 13px 28px}.hero{padding:25px 0 19px;display:block}.badge{display:inline-block;margin-top:15px}.panel-body,.results,.strategy-panel .panel-body{padding:14px}.panel-head{padding:14px}.metrics{gap:7px}.metric{padding:10px}.metric strong{font-size:20px}.forecast-table,.scenario-table{font-size:10px}.scenario-table th,.scenario-table td{padding:7px 4px}.strategy-actions{align-items:flex-start;flex-direction:column}.footer{flex-direction:column}.health{padding:7px 9px}.brand small{font-size:9px}}
  </style>
</head>
<body>
<div class="shell">
  <header>
    <div class="brand"><div class="mark">L</div><div><strong>LAPCAST</strong><small>Race Pace Studio</small></div></div>
    <div class="health" id="health"><span class="dot" id="health-dot"></span><span id="health-text">Checking model…</span></div>
  </header>
  <section class="hero">
    <div><div class="eyebrow">Decision support · local workspace</div><h1>Read the pace.<br>Plan the window.</h1><p>Import a public OpenF1 session or enter laps manually. Build a short-horizon pace forecast, then compare pit-window scenarios with your own assumptions.</p></div>
    <div class="badge">OpenF1 + manual · refresh on demand</div>
  </section>
  <div class="notice"><b>Use responsibly:</b> OpenF1 data is fetched only when requested and cached locally. Pit-loss and fresh-tyre inputs are assumptions. Historical-session forecasts are replay scenarios—not live predictions or operational strategy recommendations.</div>
  <main class="layout">
    <section class="panel" aria-labelledby="input-heading">
      <div class="panel-head"><h2 id="input-heading">Session inputs</h2><span class="step">01 · Pace setup</span></div>
      <div class="panel-body">
        <div class="import-box">
          <div class="import-title">Import real session data <span>OpenF1 · public</span></div>
          <p class="import-copy">Choose a session and driver to fill the pace form from cleaned laps. OpenF1 public history starts in 2023, so earlier seasons are not available here. First fetch needs internet; refresh bypasses the local cache. Completed sessions are replay data, not out-of-sample validation.</p>
          <div class="import-grid">
            <div class="field"><label for="data-year">Season year</label><input id="data-year" type="number" min="2023" max="2035" value="2024"></div>
            <div class="field"><label for="data-type">Session type</label><select id="data-type"><option>Race</option><option>Qualifying</option><option>Practice</option><option>Sprint</option><option value="all">All</option></select></div>
            <div class="field full"><label for="data-session">Session</label><select id="data-session" disabled><option>Load sessions first</option></select></div>
            <div class="field full"><label for="data-driver">Driver · latest clean stint</label><select id="data-driver" disabled><option>Load session drivers first</option></select></div>
          </div>
          <label class="checkline"><input id="data-refresh" type="checkbox"> Fetch fresh data (bypass cache)</label>
          <div class="import-row"><button class="btn btn-secondary" id="sessions-button" type="button">1 · Load sessions</button><button class="btn btn-secondary" id="drivers-button" type="button" disabled>2 · Load drivers</button><button class="btn btn-primary" id="apply-driver-button" type="button" disabled>Use selected laps</button></div>
          <div class="import-status" id="import-status" aria-live="polite">Cached data works offline; refresh requests OpenF1.</div>
        </div>
        <form id="forecast-form">
          <div class="form-grid">
            <div class="field full"><label for="laps">Recent completed laps (seconds)</label><textarea id="laps" required>90.8
90.9
91.0</textarea><div class="hint">Oldest to newest, one per line. Exclude pit-in/out and incident laps where possible.</div></div>
            <div class="field"><label for="baseline">Stint baseline (sec)</label><input id="baseline" type="number" min="1" step="0.001" value="90.5" required></div>
            <div class="field"><label for="horizon">Forecast horizon</label><select id="horizon"><option value="1">Next 1 lap</option><option value="3" selected>Next 3 laps</option><option value="5">Next 5 laps</option></select></div>
            <div class="field"><label for="tyre-age">Tyre age (laps)</label><input id="tyre-age" type="number" min="0" step="1" value="12"></div>
            <div class="field"><label for="lap-number">Current lap</label><input id="lap-number" type="number" min="1" step="1" value="22"></div>
            <div class="field"><label for="stint-number">Stint number</label><input id="stint-number" type="number" min="1" step="1" value="2"></div>
            <div class="field"><label for="compound">Current compound</label><select id="compound"><option>SOFT</option><option selected>MEDIUM</option><option>HARD</option><option>INTERMEDIATE</option><option>WET</option><option>UNKNOWN</option></select></div>
            <div class="field"><label for="track-temp">Track temp (°C) · optional</label><input id="track-temp" type="number" step="0.1" placeholder="—"></div>
            <div class="field"><label for="air-temp">Air temp (°C) · optional</label><input id="air-temp" type="number" step="0.1" placeholder="—"></div>
            <div class="field"><label for="rainfall">Rainfall · optional</label><input id="rainfall" type="number" min="0" step="0.1" placeholder="0"></div>
            <div class="field full"><label for="circuit">Circuit label</label><input id="circuit" type="text" value="Example circuit" maxlength="80"></div>
          </div>
          <div class="button-row"><button class="btn btn-primary" id="forecast-button" type="submit">Generate pace forecast <span aria-hidden="true">→</span></button><button class="btn btn-secondary" id="example-button" type="button" title="Restore the illustrative example values">Reset example</button></div>
        </form>
      </div>
    </section>
    <div class="right-stack">
      <section class="panel" aria-labelledby="forecast-heading">
        <div class="panel-head"><h2 id="forecast-heading">Pace forecast</h2><span class="step">02 · Quantiles in seconds</span></div>
        <div id="forecast-empty" class="empty"><div><div class="empty-icon">↗</div><h3>Your forecast will appear here</h3><p>Submit session inputs to see the median pace, uncertainty range, and lap-by-lap estimates.</p></div></div>
        <div id="forecast-results" class="results" hidden>
          <div class="result-top"><h2 id="forecast-title">Forecast summary</h2><div style="display:flex;align-items:center;gap:10px"><span class="model-pill" id="model-pill">Waiting for forecast</span><button class="link-btn" id="export-button" type="button" disabled>Download report</button></div></div>
          <div class="metrics">
            <div class="metric primary"><div class="label">Next lap · median</div><strong id="metric-next">—</strong><small>seconds · p50</small></div>
            <div class="metric"><div class="label">Horizon median</div><strong id="metric-total">—</strong><small>sum of lap medians · seconds</small></div>
            <div class="metric"><div class="label">Next-lap range</div><strong id="metric-range">—</strong><small>p10 to p90 · seconds</small></div>
          </div>
          <div class="chart-wrap"><div class="chart-title"><span>Lap-time outlook</span><div class="legend"><span><i class="swatch"></i>p50</span><span><i class="swatch band"></i>p10–p90</span></div></div><svg id="forecast-chart" class="chart" viewBox="0 0 720 230" role="img" aria-label="Lap-time forecast chart"></svg></div>
          <table class="forecast-table"><thead><tr><th>Step</th><th>p10</th><th>p50</th><th>p90</th></tr></thead><tbody id="forecast-rows"></tbody></table>
        </div>
      </section>
      <section class="panel strategy-panel" aria-labelledby="strategy-heading">
        <div class="panel-head"><h2 id="strategy-heading">Pit-window scenarios</h2><span class="step">03 · Assumption-based</span></div>
        <div class="panel-body">
          <p class="strategy-intro">Compare stopping now, after a forecast lap, or staying out for this horizon. Set the scenario assumptions below; LapCast does not learn them from live race data.</p>
          <div class="strategy-controls">
            <div class="field"><label for="pit-loss">Pit loss (sec)</label><input id="pit-loss" type="number" min="0" step="0.1" value="22"></div>
            <div class="field"><label for="fresh-delta">Fresh-tyre pace offset (sec)</label><input id="fresh-delta" type="number" step="0.05" value="-1.0"></div>
            <div class="field"><label for="degradation">Degradation / lap (sec)</label><input id="degradation" type="number" min="0" step="0.01" value="0.05"></div>
            <div class="field"><label for="risk">Rank using</label><select id="risk"><option value="p10">p10 · optimistic</option><option value="p50" selected>p50 · median</option><option value="p90">p90 · conservative</option></select></div>
          </div>
          <div class="strategy-actions"><button class="btn btn-primary" id="strategy-button" type="button" disabled>Compare pit windows <span aria-hidden="true">→</span></button><span class="micro-note" id="strategy-hint">Generate a pace forecast first.</span></div>
          <div id="strategy-results" class="strategy-output" hidden></div>
        </div>
      </section>
    </div>
  </main>
  <div class="footer"><span>LapCast v0.2 · Local-first cache · No analytics</span><span><a href="/docs">API reference</a> · Forecast intervals require held-out validation</span></div>
</div>
<div class="toast" id="toast" role="alert"></div>
<script>
(() => {
  const byId = id => document.getElementById(id);
  const state = {forecast: null, payload: null, strategy: null, sessions: [], drivers: [], importedLabel: null, selectedSession: null};
  const fmt = value => Number(value).toFixed(3);
  function toast(message) {
    const node = byId('toast'); node.textContent = message; node.classList.add('show');
    window.setTimeout(() => node.classList.remove('show'), 6000);
  }
  function readPayload() {
    const laps = byId('laps').value.split(/[\s,;]+/).map(x => x.trim()).filter(Boolean).map(Number);
    if (!laps.length || laps.some(x => !Number.isFinite(x) || x <= 0)) throw new Error('Enter one or more positive lap times in seconds.');
    const baseline = Number(byId('baseline').value);
    if (!Number.isFinite(baseline) || baseline <= 0) throw new Error('Stint baseline must be a positive time in seconds.');
    const optionalNumber = id => byId(id).value.trim()==='' ? null : Number(byId(id).value);
    const weather = [optionalNumber('track-temp'),optionalNumber('air-temp'),optionalNumber('rainfall')];
    if (weather.some(value => value!==null && !Number.isFinite(value))) throw new Error('Optional weather values must be numeric.');
    return {
      recent_laps: laps, stint_baseline: baseline, horizon: Number(byId('horizon').value),
      tyre_age: Number(byId('tyre-age').value), stint_number: Number(byId('stint-number').value),
      lap_number: Number(byId('lap-number').value), compound: byId('compound').value,
      circuit_id: byId('circuit').value.trim() || 'unknown',
      track_temperature: weather[0], air_temperature: weather[1], rainfall: weather[2]
    };
  }
  async function request(path, body) {
    const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
    return data;
  }
  async function getJson(path) {
    const response=await fetch(path);const data=await response.json().catch(()=>({}));
    if(!response.ok)throw new Error(data.detail||`Request failed (${response.status})`);
    return data;
  }
  function importStatus(message,kind='') {
    const node=byId('import-status');node.textContent=message;node.className=`import-status ${kind}`;
  }
  const refreshSuffix=()=>byId('data-refresh').checked?'&refresh=true':'';
  byId('sessions-button').addEventListener('click',async()=>{
    const button=byId('sessions-button');button.disabled=true;button.textContent='Loading…';
    importStatus('Connecting to OpenF1 or reading the local session cache…');
    try {
      const year=Number(byId('data-year').value), type=byId('data-type').value;
      if(!Number.isInteger(year)||year<2023||year>2035)throw new Error('OpenF1 covers 2023 onward. Choose a season year from 2023 to 2035.');
      const params=new URLSearchParams({year:String(year),session_type:type});
      if(byId('data-refresh').checked)params.set('refresh','true');
      const data=await getJson(`/api/sessions?${params.toString()}`);state.sessions=data.sessions||[];
      const select=byId('data-session');select.innerHTML='';
      if(!state.sessions.length){select.add(new Option('No matching sessions found',''));select.disabled=true;byId('drivers-button').disabled=true;throw new Error('No matching sessions found. Try another year or session type.');}
      for(const session of state.sessions){
        const date=(session.date_start||'').slice(0,10);const label=`${date} · ${session.circuit} · ${session.session_name} · ${session.country}`.replace(/\s·\s*$/,'');
        select.add(new Option(label,String(session.session_key)));
      }
      select.disabled=false;byId('drivers-button').disabled=false;byId('data-driver').disabled=true;byId('apply-driver-button').disabled=true;
      importStatus(`${state.sessions.length} ${type==='all'?'':type+' '}session(s) loaded for ${year}. Select one, then load its drivers.`, 'good');
    } catch(error){importStatus(error.message||'Could not load sessions.','error');}
    finally{button.disabled=false;button.textContent='1 · Load sessions';}
  });
  byId('data-session').addEventListener('change',()=>{byId('data-driver').disabled=true;byId('apply-driver-button').disabled=true;});
  byId('drivers-button').addEventListener('click',async()=>{
    const key=byId('data-session').value;if(!key){importStatus('Select a session first.','error');return;}
    const button=byId('drivers-button');button.disabled=true;button.textContent='Loading…';
    importStatus('Cleaning session laps and preparing driver stints…');
    try{
      const data=await getJson(`/api/sessions/${encodeURIComponent(key)}/drivers${refreshSuffix()}`);
      state.drivers=data.drivers||[];state.selectedSession=data.session;
      const select=byId('data-driver');select.innerHTML='';
      if(!state.drivers.length)throw new Error('No drivers had clean laps available in this session.');
      for(const driver of state.drivers){const label=`${driver.name}${driver.acronym?' · '+driver.acronym:''} · lap ${driver.current_lap} · ${driver.compound}`;select.add(new Option(label,driver.driver_number));}
      select.disabled=false;byId('apply-driver-button').disabled=false;
      const date=(data.session.date_start||'').slice(0,10);
      importStatus(`${data.clean_laps} clean lap rows · ${state.drivers.length} drivers · ${data.session.circuit}, ${date}. Historical sessions are replay inputs, not live forecasts.`, 'good');
      if(data.data_warnings?.length)toast(`OpenF1 data note: ${data.data_warnings[0]}`);
    }catch(error){importStatus(error.message||'Could not load driver laps.','error');}
    finally{button.disabled=false;button.textContent='2 · Load drivers';}
  });
  byId('apply-driver-button').addEventListener('click',async()=>{
    const driver=state.drivers.find(item=>item.driver_number===byId('data-driver').value);
    if(!driver){importStatus('Select a driver first.','error');return;}
    const payload={...driver.forecast_input,horizon:Number(byId('horizon').value)};
    byId('laps').value=payload.recent_laps.join('\n');byId('baseline').value=payload.stint_baseline;
    byId('tyre-age').value=payload.tyre_age;byId('lap-number').value=payload.lap_number;
    byId('stint-number').value=payload.stint_number;byId('compound').value=payload.compound;
    byId('circuit').value=payload.circuit_id;
    byId('track-temp').value=payload.track_temperature??'';byId('air-temp').value=payload.air_temperature??'';byId('rainfall').value=payload.rainfall??'';
    const session=state.selectedSession||{};state.importedLabel=`${session.circuit} · ${driver.name} · lap ${driver.current_lap}`;
    const button=byId('apply-driver-button');button.disabled=true;button.textContent='Forecasting…';
    try{const result=await request('/forecast',payload);showForecast(result,payload);importStatus(`Imported ${driver.clean_laps_available} clean laps from ${session.circuit}; forecast generated for ${driver.name}.`,'good');}
    catch(error){importStatus(error.message||'Could not forecast this driver.','error');}
    finally{button.disabled=false;button.textContent='Use selected laps';}
  });
  function drawChart(rows) {
    const svg = byId('forecast-chart'), W=720,H=230,L=48,R=18,T=13,B=31;
    const values = rows.flatMap(r => [r.p10_seconds,r.p90_seconds]);
    let min=Math.min(...values), max=Math.max(...values); if (max-min < .1) {min-=.5;max+=.5;}
    const pad=(max-min)*.12; min-=pad; max+=pad;
    const x=i => rows.length===1 ? (L+W-R)/2 : L+i*(W-L-R)/(rows.length-1);
    const y=v => T+(max-v)*(H-T-B)/(max-min);
    const ticks=4, grid=[];
    for(let i=0;i<=ticks;i++){const val=min+(max-min)*i/ticks, yy=y(val);grid.push(`<line x1="${L}" y1="${yy}" x2="${W-R}" y2="${yy}" stroke="#263442"/><text x="${L-8}" y="${yy+4}" text-anchor="end" fill="#8494a4" font-size="10">${val.toFixed(1)}</text>`);}
    const upper=rows.map((r,i)=>`${x(i)},${y(r.p90_seconds)}`).join(' '), lower=rows.slice().reverse().map((r,j)=>`${x(rows.length-1-j)},${y(r.p10_seconds)}`).join(' ');
    const median=rows.map((r,i)=>`${i?'L':'M'} ${x(i)} ${y(r.p50_seconds)}`).join(' ');
    const points=rows.map((r,i)=>`<circle cx="${x(i)}" cy="${y(r.p50_seconds)}" r="4" fill="#ff806c" stroke="#171c22" stroke-width="2"/><text x="${x(i)}" y="${H-7}" text-anchor="middle" fill="#95a4b2" font-size="10">Lap +${r.step}</text>`).join('');
    svg.innerHTML=`${grid.join('')}<polygon points="${upper} ${lower}" fill="#ff715f" fill-opacity=".15" stroke="none"/><path d="${median}" fill="none" stroke="#ff806c" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>${points}`;
  }
  function showForecast(data, payload) {
    state.forecast=data; state.payload=payload; state.strategy=null;
    byId('strategy-results').hidden=true;byId('export-button').disabled=false;
    byId('forecast-empty').hidden=true; byId('forecast-results').hidden=false;
    const rows=data.forecast;
    byId('forecast-title').textContent=`${state.importedLabel || payload.circuit_id} · ${payload.compound} · ${rows.length}-lap outlook`;
    const calibrated=data.interval_calibrated;
    const modelName=(data.model_name||'model').replaceAll('_',' ');
    byId('model-pill').textContent = data.source==='model'
      ? `${modelName} · ${calibrated ? 'race-calibrated intervals' : 'intervals not calibrated'}`
      : 'Fallback persistence · not calibrated';
    byId('metric-next').textContent=fmt(rows[0].p50_seconds);
    byId('metric-total').textContent=fmt(rows.reduce((sum,r)=>sum+r.p50_seconds,0));
    byId('metric-range').textContent=`${fmt(rows[0].p10_seconds)}–${fmt(rows[0].p90_seconds)}`;
    byId('forecast-rows').innerHTML=rows.map(r=>`<tr><td>Lap +${r.step}</td><td>${fmt(r.p10_seconds)}</td><td class="median">${fmt(r.p50_seconds)}</td><td>${fmt(r.p90_seconds)}</td></tr>`).join('');
    drawChart(rows);
    byId('strategy-button').disabled=false;
    byId('strategy-hint').textContent='Rank scenarios over the same forecast horizon.';
    const kind=data.training_data_is_synthetic===true?'synthetic training data':data.training_data_is_synthetic===false?'real-data artifact':'training-data source unknown';
    if(data.source==='model' && data.training_data_is_synthetic===true) toast('This artifact was trained on synthetic data. Treat the forecast as a demo only.');
    if(data.source==='model' && !calibrated) byId('strategy-hint').textContent=`${kind}; forecast interval calibration is not active.`;
  }
  byId('forecast-form').addEventListener('submit', async event => {
    event.preventDefault(); state.importedLabel=null; const button=byId('forecast-button'); button.disabled=true; button.textContent='Calculating forecast…';
    try { const payload=readPayload(); const data=await request('/forecast',payload); showForecast(data,payload); }
    catch(error){toast(error.message || 'Could not generate forecast.');}
    finally {button.disabled=false; button.innerHTML='Generate pace forecast <span aria-hidden="true">→</span>';}
  });
  byId('example-button').addEventListener('click',()=>{state.importedLabel=null;state.selectedSession=null;byId('laps').value='90.8\n90.9\n91.0';byId('baseline').value='90.5';byId('horizon').value='3';byId('tyre-age').value='12';byId('lap-number').value='22';byId('stint-number').value='2';byId('compound').value='MEDIUM';byId('track-temp').value='';byId('air-temp').value='';byId('rainfall').value='';byId('circuit').value='Example circuit';});
  byId('strategy-button').addEventListener('click',async()=>{
    if(!state.payload){toast('Generate a pace forecast first.');return;}
    const button=byId('strategy-button');button.disabled=true;button.textContent='Comparing scenarios…';
    try {
      const body={forecast:state.payload,pit_loss_seconds:Number(byId('pit-loss').value),fresh_tyre_delta_seconds:Number(byId('fresh-delta').value),fresh_tyre_degradation_seconds_per_lap:Number(byId('degradation').value),risk_quantile:byId('risk').value};
      if(![body.pit_loss_seconds,body.fresh_tyre_delta_seconds,body.fresh_tyre_degradation_seconds_per_lap].every(Number.isFinite)) throw new Error('Pit scenario assumptions must be numeric.');
      const data=await request('/strategy',body);state.strategy=data;const sorted=data.scenarios.slice().sort((a,b)=>a.decision_score_seconds-b.decision_score_seconds);
      const name=data.recommended_scenario.replaceAll('_',' ');
      byId('strategy-results').hidden=false;
      byId('strategy-results').innerHTML=`<div class="decision"><small>Lowest ${data.risk_quantile_used} score within this horizon</small><strong>${name}</strong></div><table class="scenario-table"><thead><tr><th>Scenario</th><th>p10–p90 total (sec)</th><th>p50 (sec)</th><th>${data.risk_quantile_used} score</th></tr></thead><tbody>${sorted.map((s,i)=>`<tr class="${i===0?'best':''}"><td>${s.action.replaceAll('_',' ')}</td><td>${fmt(s.total_time_quantiles_seconds.p10)}–${fmt(s.total_time_quantiles_seconds.p90)}</td><td>${fmt(s.total_time_quantiles_seconds.p50)}</td><td>${fmt(s.decision_score_seconds)}</td></tr>`).join('')}</tbody></table><div class="assumption-note">Scenario only. Uses supplied pit loss and new-tyre pace/degradation assumptions; no traffic, rivals, safety-car probability, fuel, or full-race optimization.</div>`;
    } catch(error){toast(error.message || 'Could not compare pit scenarios.');}
    finally{button.disabled=false;button.innerHTML='Compare pit windows <span aria-hidden="true">→</span>';}
  });
  byId('export-button').addEventListener('click',()=>{
    if(!state.forecast||!state.payload){toast('Generate a forecast before exporting.');return;}
    const report={product:'LapCast',version:'0.2',generated_at:new Date().toISOString(),input:state.payload,forecast:state.forecast,pit_scenario:state.strategy,source_session:state.selectedSession};
    const blob=new Blob([JSON.stringify(report,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob);
    const link=document.createElement('a');link.href=url;link.download=`lapcast_report_${new Date().toISOString().replace(/[:.]/g,'-')}.json`;
    document.body.appendChild(link);link.click();link.remove();URL.revokeObjectURL(url);
  });
  async function loadHealth(){
    try {const response=await fetch('/health');const data=await response.json();const dot=byId('health-dot');
      if(data.model_loaded){dot.classList.add('ready');byId('health-text').textContent='Trained model loaded';}
      else {dot.classList.add('bad');byId('health-text').textContent='Fallback mode · no trained model';}
    } catch(_){byId('health-dot').classList.add('bad');byId('health-text').textContent='API unavailable';}
  }
  loadHealth();
})();
</script>
</body>
</html>"""
