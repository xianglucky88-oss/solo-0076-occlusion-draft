import { number } from './dom.js';
import { table } from './table.js';
const names = {boundary:'开边', silhouette:'轮廓', crease:'折边'};
export function showEvidence(target, segments, selection) {
    const subset = selection === 'all' ? segments : segments.filter(row => row.edge.join('–') === selection);
    const rows = subset.slice(0,160).map(row => [row.edge.join('–'),names[row.feature],`${number(row.from,5)} 到 ${number(row.to,5)}`,row.blocked_by.join('、') || '可见']);
    target.replaceChildren(table(['顶点边','边类别','参数区间','遮挡面'],rows));
    if (subset.length > rows.length) {
        const note = document.createElement('p');
        note.textContent = `已显示 ${rows.length} 条。完整证据可下载。`;
        target.append(note);
    }
}
