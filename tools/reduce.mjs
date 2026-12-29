// Meshoptimizer is optional and installed outside the plugin.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const { MeshoptSimplifier: opt } = await import(pathToFileURL(process.argv[2]).href);
await opt.ready;
const parts = JSON.parse(readFileSync(0, 'utf8'));
const result = parts.map(({ positions, indices, limit }) => {
    const [reduced] = opt.simplify(new Uint32Array(indices),
        new Float32Array(positions), 3, 3 * limit, 1, ['RegularizeLight']);
    return Array.from(reduced);
});
process.stdout.write(JSON.stringify(result));
