// Local view only. No storage, device control or network access.
(() => {
  const form = document.getElementById('planner');
  const fields = [...form.querySelectorAll('input')];
  const view = name => document.getElementById('plan-'+name);
  const units = {duration:'s',spacing:'Hz',cycles:'',edge:'Hz',top:'Hz',alias:'Hz',margin:'Hz'};
  const format = new Intl.NumberFormat('en-US',{maximumSignificantDigits:8});
  function refresh() {
    const result = planRecord(...fields.map(el=>el.valueAsNumber));
    for(const [key,unit] of Object.entries(units)){
      view(key).textContent = result ? (format.format(result[key])+' '+unit).trim() : '—';
    }
    view('advice').className = result?.status === "Grid fits" ? 'check' : 'notice';
    view('status').textContent = result?.status ?? 'Check entries';
    view('action').textContent = result?.action ?? 'Use positive numbers, at least two samples and a whole harmonic number.';
  }
  for(const button of form.querySelectorAll('button[data-plan]')){
    button.addEventListener('click',()=>{
      const values = button.dataset.plan.split(',');
      fields.forEach((input,i)=>input.value=values[i]);
      refresh();
    });
  }
  form.addEventListener('input',refresh);
  form.addEventListener('submit',event=>event.preventDefault());
  refresh();
})();
