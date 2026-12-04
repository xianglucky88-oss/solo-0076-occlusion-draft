import { boot } from './editor.js';
import { views } from './views.js';
import { display } from './canvas.js';
import { showEvidence } from './evidence.js';
import { save } from './file.js';
import { client } from './http.js';
import { perspectiveOverlay, syncFromInput } from './perspective.js';
const view = document.querySelector('#view');
const edge = document.querySelector('#edge');
const hidden = document.querySelector('#hidden');
const preview = document.querySelector('#preview');
let result;
function refresh() {
    if (!result) return;
    display(preview, result, hidden.checked);
    showEvidence(document.querySelector('#evidence'), result.segments, edge.value);
}
const api = client('/api/occlusion-draft');
const work = boot('/api/occlusion-draft', output => {
    result = output;
    const before = edge.value;
    const keys = [...new Set(output.segments.map(row => row.edge.join('–')))];
    edge.replaceChildren(new Option('全部边', 'all'), ...keys.map(key => new Option(key, key)));
    edge.value = keys.includes(before) ? before : 'all';
    const mode = output.mode === 'perspective' ? '透视' : '正交';
    document.querySelector('#counts').textContent =
        `${mode} · 可见 ${output.visible} · 隐藏 ${output.hidden} · 投影为点/近面内 ${output.skipped}`;
    refresh();
}, input => {
    const payload = { ...input, ...views[view.value] };
    const overlay = perspectiveOverlay();
    if (overlay.eye) {
        Object.assign(payload, overlay);
    } else {
        // 关闭透视时显式剥离，避免编辑器 JSON 中残留的 eye 仍触发透视。
        delete payload.eye;
        delete payload.focal;
        delete payload.near;
    }
    return payload;
}, {
    sample: api.sample,
    onLoaded: input => syncFromInput(input),
});
view.addEventListener('change', work.recompute);
hidden.addEventListener('change', refresh);
edge.addEventListener('change', refresh);
document.querySelector('#perspective').addEventListener('change', work.recompute);
document.querySelector('#perspective-sample').addEventListener('click', async () => {
    const sample = await api.perspectiveSample();
    syncFromInput(sample);
    await work.loadInput(sample);
});
document.querySelector('#svg').addEventListener('click', () => {
    if (result) save('消隐线图.svg', hidden.checked ? result.svg : result.visible_svg, 'image/svg+xml');
});
document.querySelector('#json').addEventListener('click', () => {
    if (result) save('消隐证据.json', JSON.stringify(result.segments, null, 2));
});
