import { client } from './http.js';
import { element, number } from './dom.js';
import { table } from './table.js';
import { views } from './views.js';
import { save } from './file.js';

const api = client('/api/occlusion-draft/cleanline');
const scale = document.querySelector('#cl-scale');
const minStroke = document.querySelector('#cl-min');
const terminals = document.querySelector('#cl-terminals');
const result = document.querySelector('#cl-result');
const source = document.querySelector('#source');
const view = document.querySelector('#view');
let svg;

function readOrder() {
    const list = terminals.value.split(/[,，\s]+/).filter(Boolean).map(Number);
    if (list.length < 2 || list.length > 6 || list.some(v => !Number.isInteger(v) || v < 0)) {
        throw new Error('请给二至六个非负整数源顶点');
    }
    if (new Set(list).size !== list.length) throw new Error('源顶点重复');
    return { scale: Number(scale.value), min_stroke: Number(minStroke.value), terminals: list };
}

function payload() {
    let input;
    try { input = JSON.parse(source.value); }
    catch { throw new Error('请检查项目 JSON 格式'); }
    return { input: { ...input, ...views[view.value] }, order: readOrder() };
}

function showError(message) {
    const note = element('p', message);
    note.dataset.level = 'error';
    result.replaceChildren(note);
}

function locate(edge) {
    const key = edge.join('–');
    const btn = element('button', '定位');
    btn.type = 'button';
    btn.addEventListener('click', () => {
        const select = document.querySelector('#edge');
        if (![...select.options].some(o => o.value === key)) return;
        select.value = key;
        select.dispatchEvent(new Event('change'));
        select.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
    return btn;
}

const span = s => `${number(s.from, 3)} 到 ${number(s.to, 3)}`;

function render(out) {
    svg = out.svg;
    const nodes = [];
    const summary = element('p');
    if (out.connected) {
        summary.textContent = `${out.terminals.length} 个指定顶点在同一可见线网内连通；例外保留共 ${number(out.extra_len)}，逐对最短连接需 ${number(out.pairwise_len)}（共用一段更省墨）。`;
    } else {
        summary.textContent = `接不通：被隔开的指定顶点 ${out.groups.map(g => g.join('、')).join(' ｜ ')}，已保留清线前的图。`;
        summary.dataset.level = 'error';
    }
    nodes.push(summary);
    if (svg) {
        const img = element('img');
        img.alt = '清线印样';
        img.src = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
        nodes.push(img);
    }
    const kept = out.strokes.filter(s => (out.kept_short || []).includes(s.id));
    if (kept.length) {
        nodes.push(element('h3', '例外保留的短段（点回原边）'));
        nodes.push(table(['原边', '区间', '纸面长度', ''], kept.map(s => [s.edge.join('–'), span(s), number(s.paper_len), locate(s.edge)])));
    }
    const removed = out.strokes.filter(s => !s.kept);
    if (removed.length) {
        nodes.push(element('h3', `清除的短段（${removed.length}）`));
        nodes.push(table(['原边', '区间', '纸面长度'], removed.map(s => [s.edge.join('–'), span(s), number(s.paper_len)])));
    }
    if ((out.crossings || []).length) {
        nodes.push(element('h3', '纸面交叉（不接通）'));
        nodes.push(table(['原边', '原边', '纸面位置', '深度'], out.crossings.map(c => [
            c.edge_a.join('–'), c.edge_b.join('–'),
            `(${number(c.at[0])}, ${number(c.at[1])})`,
            `${number(c.depth_a)} ↔ ${number(c.depth_b)}`,
        ])));
    }
    result.replaceChildren(...nodes);
}

export function wireCleanline(recompute) {
    document.querySelector('#cl-run').addEventListener('click', async () => {
        result.replaceChildren(element('p', '计算中…'));
        try {
            render(await api.run(payload()));
        } catch (error) {
            showError(error.message);
        }
    });
    document.querySelector('#cl-sample').addEventListener('click', async () => {
        try {
            const demo = await api.sample();
            source.value = JSON.stringify(demo.input);
            scale.value = demo.order.scale;
            minStroke.value = demo.order.min_stroke;
            terminals.value = demo.order.terminals.join(',');
            view.value = 'original';
            recompute();
            document.querySelector('#cl-run').click();
        } catch (error) {
            showError(error.message);
        }
    });
    document.querySelector('#cl-save').addEventListener('click', () => {
        if (svg) save('清线印样.svg', svg, 'image/svg+xml');
    });
}
