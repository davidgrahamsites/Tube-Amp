"""Build the part finder shell and link each hidden URL target to the interactive detail pane."""
from base import *
def make(index):
    boards=index['boards']
    hardware=sum(r['board']=='loose'for r in index['rows'])
    choices=''.join('<option value="'+key+'">'+esc(name)+'</option>'for key,name in boards.items())
    statuses=sorted({r['basis']for r in index['rows']})
    quality=''.join('<option>'+esc(v)+'</option>'for v in statuses)
    urls='<div hidden aria-hidden="true">'+''.join('<i id="'+esc(k)+'"></i>' for k in list(boards)+[q['id']for q in index['rows']])+'</div>'
    lead=heading('Drawing index','Find a part','Compare the installed shape with its source. Search by board ID, part number, value or package. The index includes both Main board versions.')
    content=lead+urls+f'''
    <div class="filters"><label>Search<input type="search" id="query" placeholder="C150, U5, J902, 8FE200…" autocomplete="off"></label>
      <label>Assembly<select id="boards"><option value="">All assemblies</option>{choices}</select></label>
      <label>Drawing basis<select id="basis"><option value="">All sources</option>{quality}</select></label><button id="clear">Clear</button></div>
    <div class="indexbox">
     <article class="card results"><div class="result-title"><h2>Parts and board features</h2><span id="hits" aria-live="polite"></span></div>
      <div id="choices" class="listing" aria-label="Matching parts"></div>
      <div class="steps"><button id="prev">← Back</button><span id="page"></span><button id="next">Next →</button></div>
     </article><article class="card inspect" id="inspect" aria-live="polite"></article>
    </div>
    <noscript>Enable JavaScript to use the part index. The board tables and the review are available on the assembly page.</noscript>
    <section class="split notes"><div><h2>Read the evidence</h2><p>Check <a href="coverage.html">all 573 B1 entries</a>, 12 proposed changes and 35 open equipment groups.</p><p>The four reference boards have 740 positions. The index adds the 132 Main P1 positions, 12 Panel P1 positions and {hardware} loose part studies. The count includes alternate designs, mounting holes and test points.</p><p>Find the mating plug under the header entry. Use the 3D view to turn the part and inspect the terminals. The STEP files have no assigned electrical ratings.</p></div>
    <div><h2>Check the limits</h2><p>Chip dimensions give length, width and thickness. Full model dimensions include the leads shown. On through-hole parts, this includes the tail below the seating face. A family drawing can cover several options. Match the exact order code before using a limit.</p><p>Open the <a href="fit.html">fit review</a> for pin checks, changed holes and remaining conflicts. The index is a design record. It does not set purchase quantities.</p></div></section>'''
    return system('packages','Part drawings',content,{'ID':'A reference such as C150. Use both the board name and the ID.',
        'Library shape':'A body from KiCad. Check the exact package against the maker drawing.',
        'Board feature':'A position that has no separate mounted body. Examples include mounting holes, copper contacts and test points.',
        'Case limit':'The model uses one or more maximum case dimensions.',
        'Family code':'The maker code points to a family size. The exact part tolerance still needs confirmation.',
        'Formed package':'A case and its leads. The model uses the stated dimensions and a trial lead shape.',
        'Space only':'A reserved volume. Obtain the exact drawing or measurements before using it as a part model.',
        'Silkscreen':'The printed labels on the board. F means front. B means back.'},
        '<script defer src="evidence/finder.js"></script><script defer src="reader/finder.js"></script>')
