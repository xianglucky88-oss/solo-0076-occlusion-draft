import { boot } from './editor.js';
import { views } from './views.js';
import { display } from './canvas.js';
import { showEvidence } from './evidence.js';
import { save } from './file.js';
import { wireCleanline } from './cleanline.js';
const view = document.querySelector('#view');
const edge = document.querySelector('#edge');
const hidden = document.querySelector('#hidden');
const preview = document.querySelector('#preview');
let result;
function refresh() {
    if (!result) return;
    display(preview,result,hidden.checked);
    showEvidence(document.querySelector('#evidence'),result.segments,edge.value);
}
const work = boot('/api/occlusion-draft', output => {
    result = output;
    const before = edge.value;
    const keys = [...new Set(output.segments.map(row => row.edge.join('–')))];
    edge.replaceChildren(new Option('全部边','all'),...keys.map(key => new Option(key,key)));
    edge.value = keys.includes(before) ? before : 'all';
    document.querySelector('#counts').textContent = `可见 ${output.visible} · 隐藏 ${output.hidden} · 投影为点 ${output.skipped}`;
    refresh();
}, input => ({...input,...views[view.value]}));
view.addEventListener('change',work.recompute);
hidden.addEventListener('change',refresh);
edge.addEventListener('change',refresh);
document.querySelector('#svg').addEventListener('click',() => {
    if (result) save('消隐线图.svg',hidden.checked ? result.svg : result.visible_svg,'image/svg+xml');
});
document.querySelector('#json').addEventListener('click',() => {
    if (result) save('消隐证据.json',JSON.stringify(result.segments,null,2));
});
wireCleanline(work.recompute);
