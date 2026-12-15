// Palette stops in KST. Night uses the original artwork and its translucent stars.
const villageSky = (() => {
    const stops = [360, 540, 1020, 1200];
    const palettes = [
        [[151,153,204], [255,207,189], [132,131,173], [244,225,226]],
        [[104,177,224], [215,238,244], [100,151,172], [237,249,251]],
        [[117,104,173], [255,173,119], [121,104,145], [245,190,162]]
    ];
    const stage = document.querySelector('.stage');
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d', {willReadFrequently:true});
    let original, output, lastKey, serverUtc, sampleTime;
    const lerp = (a, b, t) => a + (b - a) * t;

    function draw() {
        if (!original || document.hidden) return;
        const utc = new Date(serverUtc === undefined ? Date.now() : serverUtc + performance.now() - sampleTime);
        const minute = (utc.getUTCHours() * 60 + utc.getUTCMinutes() + 540) % 1440;
        let next = stops.findIndex(stop => stop > minute);
        if (next < 0) next = 0;
        const current = (next + 3) % 4;
        const remaining = (stops[next] - minute + 1440) % 1440;
        const mix = Math.max(0, 1 - remaining / 15);
        const key = current + ':' + mix;
        if (key === lastKey) return;
        lastKey = key;
        const night = lerp(Number(current === 3), Number(next === 3), mix);
        if (night === 1) {
            stage.style.removeProperty('background-image');
            return;
        }
        const from = palettes[current === 3 ? next : current];
        const to = palettes[next === 3 ? current : next];
        const [top, horizon, pines, snow] = from.map((rgb, i) =>
            rgb.map((value, channel) => lerp(value, to[i][channel], mix)));
        const src = original.data, dst = output.data;
        // Cache the 20-colour tile's palette per horizontal sky band.
        for (let y = 0; y < canvas.height; y += 32) {
            const band = Math.min(1, y / (32 * 7));
            const colors = new Map();
            const end = Math.min(y + 32, canvas.height) * canvas.width * 4;
            for (let p = y * canvas.width * 4; p < end; p += 4) {
                const red = src[p];
                const id = (red << 16) | (src[p + 1] << 8) | src[p + 2];
                let rgb = colors.get(id);
                if (!rgb) {
                    const hill = red === 44 || (red > 54 && red < 240);
                    rgb = top.map((_, c) => {
                        const day = hill ? lerp(pines[c], snow[c], (red - 44) / 136)
                                         : lerp(top[c], horizon[c], band);
                        return lerp(day, src[p + c], night);
                    });
                    colors.set(id, rgb);
                }
                dst[p] = rgb[0]; dst[p+1] = rgb[1]; dst[p+2] = rgb[2];
                dst[p+3] = lerp(255, src[p+3], night);
            }
        }
        ctx.putImageData(output, 0, 0);
        stage.style.backgroundImage = 'url("' + canvas.toDataURL() + '")';
    }

    const tile = new Image();
    tile.onload = () => {
        if (!ctx) return;
        canvas.width = tile.naturalWidth;
        canvas.height = tile.naturalHeight;
        ctx.drawImage(tile, 0, 0);
        original = ctx.getImageData(0, 0, canvas.width, canvas.height);
        output = ctx.createImageData(canvas.width, canvas.height);
        draw();
    };
    tile.src = 'art/village_band_bg.png';
    setInterval(draw, 1000);
    document.addEventListener('visibilitychange', draw);
    return {sync(stamp) {
        const utc = Date.parse(stamp);
        if (Number.isFinite(utc)) {
            serverUtc = utc;
            sampleTime = performance.now();
            draw();
        }
    }};
})();
