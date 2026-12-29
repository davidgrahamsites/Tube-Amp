// Both pages share one offline copy of the renderer.
if(document.querySelector('#partView'))require('./hardware.js');
else require('./app.js');
