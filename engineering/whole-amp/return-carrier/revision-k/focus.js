/* Open the local feedback network on the correct face. Reuse the native G reader. */
(() => {
'use strict';
const board=window.GBoard;
if(board.revision!=='T05-K'||board.parts.U1.pins['6']!=='FB')throw Error('Unexpected feedback board');
const z=document.getElementById('layer');
for(const el of document.querySelectorAll('button[data-gref]')){
    const r=el.dataset.gref;
    if(!['R219','U1','R220','C148'].includes(r))continue;
    el.addEventListener('click',()=>{
        z.value=board.parts[r].pose[3]==='B'?'7':'0';
        z.dispatchEvent(new Event('change'));
    });
}
document.getElementById('feedback').click();
})();
