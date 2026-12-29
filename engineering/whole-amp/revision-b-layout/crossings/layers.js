/* Compare the recorded inner-layer cuts. No board editing or network access. */
(() => {
  'use strict';
  const ui = id => document.getElementById(id), data = window.renegadeCrossings;
  const board = ui('board'), choice = ui('pair');
  function paint() {
    const records = data[board.value], q = records.trials[Number(choice.value)];
    const gone = Object.entries(q.plane_losses).map(([layer,net]) => net + ' on ' + layer);
    ui('lost').textContent = gone.length ? gone.join(' and ') : 'None';
    ui('move').textContent = q.count + ' segments · ' + q.nets + ' nets · ' + q.total_mm.toFixed(2) + ' mm';
    ui('hits').textContent = q.overlap + ' segments · ' + q.shorted_nets.length + ' nets';
    ui('extra').textContent = String(q.no_layer-q.overlap);
    ui('places').textContent = q.destinations.join(', ');
    ui('layer-list').replaceChildren(...records.layers.map(layer => {
      const row = document.createElement('li');
      const remove = q.remove.includes(layer.layer);
      row.className = remove ? 'gone' : layer.plane ? 'plane' : '';
      for (const word of [layer.layer, layer.plane ? layer.plane + ' plane' : 'Routes', String(layer.tracks), remove ? 'Remove' : 'Keep']) {
        const cell = document.createElement('span'); cell.textContent = word; row.append(cell)
      }
      return row
    }));
    const sample = q.example[0];
    if (sample) {
      const [x,y]=sample.xy_mm[0], hits=Object.entries(sample.hits)
        .map(([key,hit])=>hit.other+' on '+key);
      ui('example').textContent = sample.net+' starts at X '+x+' mm and Y '+y+' mm on '+sample.layer+
        '. Moving that segment conflicts with '+hits.join(' and ')+'.';
    } else ui('example').textContent = 'No single-segment conflict blocked every destination. Connections and planes still require review.';
    ui('selection').textContent = 'Trial '+(Number(choice.value)+1)+' of '+records.trials.length+' · '+
       records.layers.length+' layers to '+(records.layers.length-2)+' layers';
  }
  function list(){
    const trials = data[board.value].trials;
    choice.replaceChildren(...trials.map((v,j) => new Option(v.remove.join(' and '),String(j))));
    choice.value='0'; paint()
  }
  board.addEventListener('change',list);
  choice.addEventListener('change',paint);
  list()
})();
