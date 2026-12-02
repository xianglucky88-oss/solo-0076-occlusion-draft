let previewURL;

export function display(img, output, hidden) {
    const source = hidden ? output.svg : output.visible_svg;
    const previous = previewURL;
    previewURL = URL.createObjectURL(new Blob([source], { type: 'image/svg+xml' }));
    img.src = previewURL;
    if (previous) URL.revokeObjectURL(previous);
}
