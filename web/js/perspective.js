const toggle = document.querySelector('#perspective');
const fields = document.querySelector('#perspective-fields');
const inputs = {
    x: document.querySelector('#eye-x'),
    y: document.querySelector('#eye-y'),
    z: document.querySelector('#eye-z'),
    focal: document.querySelector('#focal'),
    near: document.querySelector('#near'),
};

function syncEnabled() {
    fields.disabled = !toggle.checked;
}
toggle.addEventListener('change', syncEnabled);
syncEnabled();

const num = node => {
    const v = parseFloat(node.value);
    return Number.isFinite(v) ? v : 0;
};

// 返回应叠加到工单上的透视字段；未启用时为空对象（保持正交）。
export function perspectiveOverlay() {
    if (!toggle.checked) return {};
    return {
        eye: [num(inputs.x), num(inputs.y), num(inputs.z)],
        focal: num(inputs.focal),
        near: num(inputs.near),
    };
}

export function perspectiveEnabled() {
    return toggle.checked;
}

// 从载入的工单回填表单（样例或导入文件）。
export function syncFromInput(input) {
    if (input && Array.isArray(input.eye) && input.eye.length === 3) {
        toggle.checked = true;
        inputs.x.value = input.eye[0];
        inputs.y.value = input.eye[1];
        inputs.z.value = input.eye[2];
        inputs.focal.value = input.focal ?? 1;
        inputs.near.value = input.near ?? 2;
    } else {
        toggle.checked = false;
    }
    syncEnabled();
}
