'use strict';

const $ = selector => document.querySelector(selector);
const repeat = (count, draw) => Array.from({length: count}, (_, i) => draw(i)).join('');
const theme = $('#theme-toggle');
const root = document.documentElement;
theme.setAttribute('aria-pressed', String(root.dataset.theme === 'dark'));
theme.onclick = () => {
  root.dataset.theme = root.dataset.theme === 'light' ? 'dark' : 'light';
  theme.setAttribute('aria-pressed', String(root.dataset.theme === 'dark'));
  try { localStorage.setItem('figsmith:theme', root.dataset.theme); } catch {}
};

function menu(open) {
  $('#links').classList.toggle('open', open);
  $('#menu').setAttribute('aria-expanded', String(open));
}
$('#menu').onclick = () => menu(!$('#links').classList.contains('open'));
$('#links').onclick = () => menu(false);
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && $('#links').classList.contains('open')) {
    menu(false);
    $('#menu').focus();
  }
});

function choice(selector, update) {
  const buttons = [...$(selector).querySelectorAll('button')];
  buttons.forEach((button, index) => {
    button.onclick = () => {
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
      update(index, button.textContent);
    };
  });
}

function tabs(selector, update) {
  const buttons = [...$(selector).querySelectorAll('button')];
  const panel = document.getElementById(buttons[0].getAttribute('aria-controls'));
  function activate(button) {
    buttons.forEach(b => {
      b.tabIndex = b === button ? 0 : -1;
      b.setAttribute('aria-selected', String(b === button));
    });
    panel.setAttribute('aria-labelledby', button.id);
    update(button.id);
  }
  buttons.forEach((button, i) => {
    button.onclick = () => activate(button);
    button.onkeydown = event => {
      const next = {ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: buttons.length - 1}[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const target = buttons[(next + buttons.length) % buttons.length];
      target.focus();
      activate(target);
    };
  });
  activate(buttons[0]);
}

// All SVG fragments use local constants and numbers. No URL or form text enters the markup.
const circle = (x, y, r, fill) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`;
const line = (d, color = 'currentColor', width = 1) =>
  `<path d="${d}" stroke="${color}" stroke-width="${width}" fill="none"/>`;
const label = (x, y, text, size = 14, anchor = 'middle') =>
  `<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}">${text}</text>`;
const blue = 'var(--blue)', teal = 'var(--teal)', orange = 'var(--orange)';
const colors = [blue, teal, orange];
const states = ['CD8+ Effector', 'Memory', 'Exhausted'];
const rawColors = ['#FF0000', '#00AA00', '#FF0000'];

$('#vesicles').innerHTML = [[200,157],[181,183],[205,176],[191,201],[169,166],[161,197],[208,139],[190,170],[199,187]]
  .map(([x,y], i) => circle(x,y,4 + i % 4,'var(--ocean)') + circle(x-1,y-1,1.6,'var(--sky)')).join('');
$('#receptors').innerHTML = [
  [60,83,-135],[97,58,-112],[145,49,-81],[193,70,-48],[35,132,178],[45,202,153],[94,239,114],[176,246,65],
  [301,83,-139],[361,49,-100],[419,57,-54],[465,108,-21],[471,181,23],[437,230,55],[375,250,94],[313,232,135]
].map(([x,y,angle], i) => `<g transform="translate(${x} ${y}) rotate(${angle})" stroke="${i < 8 ? 'var(--sea)' : 'var(--russet)'}">
  <path d="M-5 0H9l5-5M9 0l5 5"/>${i < 8 ? '' : circle(11,0,4,'var(--rose)')}</g>`).join('');

// Synthetic, fixed pairs in score units. Each row represents one donor.
const samples = [
  [[7,64],[9,72],[11,65],[12,79],[14,73],[16,68],[18,80],[19,75],[21,84],[22,70],[24,88],[26,79],[27,92],[29,81],[31,87],[34,91]],
  [[35,42],[37,36],[39,50],[41,43],[43,56],[44,49],[46,40],[48,53],[50,47],[52,59],[54,55],[55,64],[58,48],[59,60],[62,56],[64,67]],
  [[65,13],[67,20],[69,9],[71,25],[73,17],[75,13],[77,22],[79,30],[80,16],[82,25],[84,21],[86,34],[88,29],[90,24],[92,37],[95,31]]
];
const donors = samples.flatMap((pairs, group) => pairs.map(([x,y]) => ({x,y,group})));
const X = x => 58 + x * 4.32;
const Y = y => 215 - y * 1.98;
function mark(x,y,group,raw = false) {
  const color = raw ? rawColors[group] : colors[group];
  if (group === 0 || raw) return circle(x,y,4.6,color);
  if (group === 1) return `<rect x="${x-4.3}" y="${y-4.3}" width="8.6" height="8.6" fill="${color}"/>`;
  return `<path d="M${x} ${y-5.6}l5.6 10h-11.2Z" fill="${color}"/>`;
}
function fit(points) {
  const mean = key => points.reduce((sum,p) => sum + p[key],0) / points.length;
  const mx = mean('x'), my = mean('y');
  const slope = points.reduce((sum,p) => sum + (p.x-mx)*(p.y-my),0) /
    points.reduce((sum,p) => sum + (p.x-mx)**2,0);
  const predict = x => my + slope * (x-mx);
  const a = Math.min(...points.map(p => p.x)) - 3, b = Math.max(...points.map(p => p.x)) + 3;
  return {slope, path: `M${X(a)} ${Y(predict(a))}L${X(b)} ${Y(predict(b))}`};
}
const pooled = fit(donors);
const fits = states.map((_, i) => fit(donors.filter(p => p.group === i)));
function trends(grouped) {
  if (!grouped) return `<g stroke-dasharray="6 4">${line(pooled.path,'currentColor',1.9)}</g>`;
  return fits.map((fit,i) => line(fit.path, colors[i],2.3)).join('');
}
function axes(xTitle, yTitle, xTicks, yTicks, raw) {
  const grid = `<rect x="58" y="17" width="432" height="198" fill="#dedede" stroke="#555" stroke-width="3"/>
    ${repeat(17,i => line(`M${82+i*24} 17v198`,'#aaa'))}${repeat(10,i => line(`M58 ${35+i*18}h432`,'#aaa'))}`;
  const size = raw ? 10 : 13;
  return (raw ? grid : '') + line('M58 17V215H490') +
    xTicks.map((t,i) => {
      const x = X(i*100/(xTicks.length-1));
      return line(`M${x} 215v4`) + label(x,234,t,size);
    }).join('') + yTicks.map((t,i) => {
      const y = Y(i*100/(yTicks.length-1));
      return line(`M54 ${y}h4`) + label(48,y+4,t,size,'end');
    }).join('') + label(274,257,xTitle,size+2) +
    `<g transform="translate(15 116) rotate(-90)">${label(0,0,yTitle,size+2)}</g>`;
}
const percent = [0,25,50,75,100];
function scatter(raw) {
  return axes('Exhaustion score','Cytotoxicity (%)',percent,percent,raw) +
    `<g stroke="var(--paper)" stroke-width=".85">${donors.map(p => mark(X(p.x),Y(p.y),p.group,raw)).join('')}</g>`;
}

$('#legend').innerHTML = states.map((s,i) =>
  `<span><svg viewBox="0 0 14 14" aria-hidden="true">${mark(7,7,i)}</svg>${s}</span>`).join('');
const plot = $('#scatter');
plot.innerHTML = scatter(false) + '<g id="lines"></g><g id="lens"></g>';
function setView(grouped) {
  $('#lines').innerHTML = trends(grouped);
  $('#finding').textContent = grouped
    ? 'Within each subtype, the slope is positive (' + fits.map(f => '+' + f.slope.toFixed(2)).join(', ') + ').'
    : 'Pooled slope ' + pooled.slope.toFixed(2) + ' · Split by subtype to see Simpson’s paradox.';
}
choice('#trends', setView);
setView(false);
let selected = 0;
function inspect(index) {
  selected = Math.max(0, Math.min(donors.length-1,index));
  const {x,y,group} = donors[selected];
  const text = `D${String(selected+1).padStart(2,'0')} · ${states[group]} · Exhaustion ${x} · Cytotoxicity ${y}%`;
  $('#readout').textContent = text;
  plot.setAttribute('aria-valuenow', selected+1);
  plot.setAttribute('aria-valuetext', text);
  $('#lens').innerHTML = `<g stroke-dasharray="2 4" opacity=".6">${line(`M58 ${Y(y)}H${X(x)}V215`)}</g>
    <circle cx="${X(x)}" cy="${Y(y)}" r="10" stroke="currentColor" stroke-width="1.5" fill="var(--paper)"/>${mark(X(x),Y(y),group)}`;
}
function nearest(event) {
  const box = plot.getBoundingClientRect();
  const distance = p => Math.hypot(X(p.x)-(event.clientX-box.left)*510/box.width, Y(p.y)-(event.clientY-box.top)*264/box.height);
  const index = donors.reduce((best,p,i) => distance(p) < distance(donors[best]) ? i : best,0);
  if (index !== selected) inspect(index);
}
plot.onpointermove = plot.onpointerdown = nearest;
plot.onkeydown = event => {
  const index = {ArrowRight:selected+1, ArrowUp:selected+1, ArrowLeft:selected-1, ArrowDown:selected-1, Home:0, End:donors.length-1}[event.key];
  if (index === undefined) return;
  event.preventDefault();
  inspect(index);
};
inspect(22);

// At a 183 mm print width, 990 SVG units correspond to 518.74 pt.
function badge(letter,x,raw) {
  return `<g font-weight="bold">${label(x,raw ? 28 + (x%7)*3 : 27,raw ? '('+letter.toUpperCase()+')' : letter,raw ? 20 : 15.27,'start')}</g>`;
}
function draftPlot(x,gene,raw) {
  const size = raw ? 9.92 : 13.4;
  const grid = `<rect width="246" height="175" fill="#ddd" stroke="#444" stroke-width="4"/>
    ${repeat(19,i => line(`M${12.3*(i+1)} 0v175`,'#aaa'))}
    ${repeat(13,i => line(`M0 ${12.5*(i+1)}h246`,'#aaa'))}`;
  return `<g transform="translate(${x} 64)">
    <g font-style="${raw ? 'normal' : 'italic'}">${label(123,-20,gene,raw ? 13 : 18)}</g>
    ${raw ? grid : line('M0 0V175H246')}
    ${repeat(5,i => line(`M${i*61.5} 175v5M-5 ${i*43.75}h5`) + label(i*61.5,195,i*6,size) + label(-10,i*43.75+4,100-i*25,size,'end'))}
    ${raw ? repeat(24,i => label(i*10.25,186,i+'.0',size)) : ''}
    ${label(123,218,'Time (h)',size)}<g transform="translate(-42 88) rotate(-90)">${label(0,0,'Expression (%)',size)}</g>
    ${[0,1].map(group => {
      const color = raw ? rawColors[group] : colors[group];
      const points = Array.from({length:25},(_,i) => [i*10.25, 148 - i*(gene==='TP53' ? 4.6 : 3.6) +
        Math.sin(i*.42+group)*12 + Math.cos(i*5+group)*8 + group*(i*2-22)]);
      return line('M'+points.map(p=>p.join(' ')).join('L'),color,raw?3:1.6) +
        points.map(([x,y]) => mark(x,y,group,raw)).join('');
    }).join('')}
  </g>`;
}
function plate(raw) {
  return badge('a',16,raw) + badge('b',333,raw) + badge('c',660,raw) +
    (raw ? '<rect x="27" y="56" width="278" height="187" fill="#ddd" stroke="#555" stroke-width="4"/>' : '') +
    '<use href="#synapse" transform="translate(9 48) scale(.63)"/>' +
    label(165,39,'Cell interaction',raw ? 12 : 17) +
    circle(54,266,5,raw ? rawColors[0] : blue) + label(66,271,'Control',raw ? 10 : 14,'start') +
    mark(165,266,1,raw) + label(177,271,'Treatment',raw ? 10 : 14,'start') +
    draftPlot(392,'TP53',raw) + draftPlot(719,'Trp53',raw);
}
$('#before').innerHTML = plate(true);
$('#after').innerHTML = plate(false);
const range = $('.compare input');
range.oninput = () => {
  $('.compare').style.setProperty('--split',range.value + '%');
  range.setAttribute('aria-valuetext',range.value + '% draft, ' + (100-range.value) + '% edited');
};
range.oninput();
// Use the full plate width rather than the browser's inset range track.
function drag(event) {
  const {left,width} = range.getBoundingClientRect();
  range.value = Math.round((event.clientX-left)*100/width);
  range.oninput();
}
range.onpointerdown = event => {
  if (!event.isPrimary || event.button !== 0) return;
  event.preventDefault();
  range.focus({preventScroll:true});
  range.setPointerCapture(event.pointerId);
  drag(event);
};
range.onpointermove = event => {
  if (range.hasPointerCapture(event.pointerId)) drag(event);
};

// Journal studies use the same geometry in both revisions.
function niche(raw) {
  const palette = raw ? rawColors : colors;
  const tissue = 'M58 141Q35 78 124 62T278 69Q421 33 447 122T390 241Q337 266 245 240T102 238Q36 226 58 141Z';
  return `<path d="${tissue}" fill="var(--wash)" stroke="var(--stone)"/>
    ${repeat(9,row => repeat(19,col => {
      const x = 71+col*19.5 + (row%2)*10, y = 76+row*19 + 6*Math.sin(col);
      if ((row===0 || row===8) && (col<3 || col>16)) return '';
      const state = Math.abs(col-6+Math.sin(row)*2)<3 ? 0 : col+Math.cos(row)*2>12 ? 2 : 1;
      return `<g opacity="${.6+.35*Math.sin(row+col*3)**2}">${circle(x,y,8.7,palette[state])}${circle(x+1,y-1,3.7,'var(--paper)')}</g>`;
    }))}
    ${line('M155 59Q237 99 182 170T187 249','var(--paper)',6)}
    ${states.map((s,i) => circle(63+151*i,286,5,palette[i]) + label(74+151*i,291,s,14,'start')).join('')}`;
}
function delivery(raw) {
  const [a,b] = raw ? rawColors : colors;
  return `<circle cx="113" cy="158" r="68" fill="var(--wash)" stroke="${a}" stroke-width="5"/>
    ${repeat(44,i => `<g transform="translate(113 158) rotate(${i*360/44})">${circle(0,70,4,a)}${line('M-2 65v-8M2 65v-8',a,1.5)}</g>`)}
    ${line('M79 172q6-56 17-23t21 2t19 4t15-12',b,5)}
    ${line('M210 158h47l-9-7m9 7-9 7','currentColor',1.6)}
    <path d="M328 147q-52-64 36-71t68 59q42 15 9 66t-92 15q-43 3-21-69" fill="var(--sky)" stroke="${a}" stroke-width="2"/>
    ${repeat(15,i => line(`M${293+i*12} ${155+16*Math.sin(i*.6)}v${-32*Math.sin(i*.6)}`,'var(--stone)'))}
    ${[1,-1].map(s => line('M'+Array.from({length:85},(_,i)=>`${293+i*2} ${155+s*16*Math.sin(i*.1)}`).join('L'),a,3)).join('')}
    ${line('M312 184h94q30 0 14 17t-10-5',b,4)}
    ${label(113,261,'Lipid nanoparticle',16)}${label(385,261,'Cas9 complex',16)}
    ${label(113,284,'RNA cargo',13)}${label(385,284,'Guide RNA + DNA',13)}`;
}
function volcano(raw) {
  const palette = raw ? rawColors : colors;
  const hits = [[19,80,'RPL5'],[31,65,'MDM2'],[75,74,'TP53'],[87,91,'CDKN1A']];
  return axes('log₂ fold change','−log₁₀ adjusted P',[-4,-2,0,2,4],[0,2,4,6,8],raw) +
    `<g stroke-dasharray="4 4">${line('M58 174H490M220 17V215M328 17V215','var(--stone)')}</g>
    ${repeat(290,i => {
      const dx = Math.sin(i*46.9)*Math.cos(i*9.7)*45;
      const y = 3 + (Math.abs(dx)*1.45 + 7)*Math.sin(i*3.3)**2;
      const significant = y>21 && Math.abs(dx)>12.5;
      return circle(X(50+dx),Y(y),significant?3.5:2.7,significant ? palette[dx>0 ? 1 : 0] : 'var(--stone)');
    })}
    <g font-style="${raw?'normal':'italic'}">${hits.map(([x,y,gene]) =>
      circle(X(x),Y(y),4,palette[x>50?1:0]) + label(X(x),Y(y)-10,gene,raw ? 10 : 14)).join('')}</g>`;
}
function survival(raw) {
  const palette = raw ? rawColors : colors;
  const groups = [[100,94,93,86,82,80,76,76,73,69,62,61,61],[100,94,83,74,61,49,44,36,30,26,17,12,12]];
  return axes('Follow-up (months)','Survival (%)',[0,6,12,18,24],percent,raw) +
    groups.map((values,i) => {
      const path = offset => values.map((v,j) => {
        const y = Y(Math.min(100, v + offset*Math.sqrt(j)*3));
        return j ? `H${58+j*36}V${y}` : `M58 ${y}`;
      }).join('');
      // Build a closed ribbon by walking the lower step function backwards.
      let ribbon = path(1);
      for (let j = 12; j>0; j--) ribbon += `V${Y(values[j]-3*Math.sqrt(j))}H${58+(j-1)*36}`;
      return `<path d="${ribbon}Z" fill="${palette[i]}" opacity=".18"/>` +
        line(path(0),palette[i],raw?4:2.6) + label(407,i ? 163 : 48,i ? 'Control' : 'Logic-gated CAR-T',raw ? 10 : 14);
    }).join('');
}
const studies = {
  nature: {
    title: 'Spatial Single-Cell Multiome & Subtype Paradox',
    template: 'v4_fusion_simpson_cell_subtypes', folder: 'v4_fusion',
    left: 'Spatial niche', right: 'Cell-state associations',
    art: niche, plot: raw => scatter(raw) + trends(!raw)
  },
  cell: {
    title: 'Genome-Wide CRISPR Perturbation Volcano + Delivery Mechanism',
    template: 'v4_fusion_crispr_screen_volcano', folder: 'v4_fusion',
    left: 'Delivery mechanism', right: 'Perturbation screen',
    art: delivery, plot: volcano
  },
  science: {
    title: 'Logic-Gated CAR-T Immune Synapse & Survival Kinetics',
    template: 'v4_fusion_cart_survival_km', folder: 'v4_fusion',
    left: 'Dual recognition', right: 'Kaplan–Meier estimate with 95% CI',
    art: raw => `<use href="#synapse" transform="translate(22 16) scale(.91)"/>
      ${label(250,273,'Antigen A + Antigen B',raw ? 11 : 16)}${label(250,297,'AND gate',14)}`,
    plot: survival
  }
};
let currentStudy, raw = false;
function renderStudy() {
  const {title,template,folder,left,right,art,plot} = currentStudy;
  $('#study').textContent = title;
  $('#panels').classList.toggle('raw', raw);
  $('#illustration').setAttribute('aria-label',left);
  $('#chart').setAttribute('aria-label',right);
  $('#illustration').innerHTML = badge('a',10,raw) + label(250,26,left,raw ? 12 : 17) + art(raw);
  $('#chart').innerHTML = badge('b',10,raw) + label(255,26,right,raw ? 12 : 17) +
    `<g transform="translate(0 40)">${plot(raw)}</g>`;
  $('#score').textContent = raw ? 'Reviewer #2: 38/100 Blocked · Small labels · Red/green conflict'
    : 'Reviewer #2: 100/100 · 15/15 PASS · 0.00 mm data lock · Okabe-Ito CVD';
  $('#open').href = '../?template=' + template;
  $('#template-file').hidden = !folder;
  if (folder) $('#template-file').href = `../templates/${folder}/${template}.figsmith`;
}
tabs('#journals', id => { currentStudy = studies[id]; renderStudy(); });
choice('#revision', index => { raw = index === 0; renderStudy(); });

choice('.filters', (_,category) => {
  document.querySelectorAll('#skills li').forEach(item => {
    item.hidden = category !== 'All' && item.dataset.category !== category;
  });
});

const install = $('#command').textContent;
const methods = {
  codex: [install,'Run in your terminal and select Codex in the installer.'],
  claude: ['/plugin marketplace add jameshyojaelee/FigSmith','In Claude Code, add the marketplace, then run <code>/plugin install figsmith@figsmith</code>.'],
  opencode: [install,'Run in your terminal and select OpenCode in the installer.'],
  cli: ['figsmith render --format svg --strict-audit figures/', 'With the <a class="under" href="../download/#hpc">CLI</a> installed, render a figures directory for <a class="under" href="https://github.com/jameshyojaelee/FigSmith/tree/main/plugins/quarto">Quarto</a> or <a class="under" href="https://github.com/jameshyojaelee/FigSmith/tree/main/plugins/typst">Typst</a>.']
};
const copy = $('#copy');
let reset;
tabs('#agents', id => {
  clearTimeout(reset);
  copy.textContent = 'Copy';
  $('#command').textContent = methods[id][0];
  $('#instruction').innerHTML = methods[id][1];
});
copy.onclick = async () => {
  const command = $('#command').textContent;
  clearTimeout(reset);
  try {
    await navigator.clipboard.writeText(command);
    if ($('#command').textContent !== command) return;
    copy.textContent = 'Copied';
  } catch {
    const selection = window.getSelection();
    selection.selectAllChildren($('#command'));
    copy.textContent = 'Copy manually';
  }
  reset = setTimeout(() => { copy.textContent = 'Copy'; },2400);
};
