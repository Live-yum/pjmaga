import { readFile, readdir, writeFile } from 'node:fs/promises';
import { gzipSync, constants } from 'node:zlib';
const dest = new URL('../../pm/static/dist/',import.meta.url);
const html = await readFile(new URL('index.html',dest),'utf8');
const eager = new Set([...html.matchAll(/(?:src|href)="\/assets\/([^"]+)"/g)].map(m=>m[1]));
const totals = { all:{raw:0,gzip:0}, htmlEntryAndPreloads:{raw:0,gzip:0} };
for (const file of (await readdir(new URL('assets/',dest))).sort()) {
  if (!/\.(js|css)$/.test(file)) continue;
  const path = new URL('assets/'+file,dest);
  const data = await readFile(path), zip = gzipSync(data,{level:constants.Z_BEST_COMPRESSION});
  await writeFile(new URL('assets/'+file+'.gz',dest),zip);
  totals.all.raw += data.length;totals.all.gzip += zip.length;
  if (eager.has(file)) {totals.htmlEntryAndPreloads.raw += data.length;totals.htmlEntryAndPreloads.gzip += zip.length;}
  console.log((eager.has(file) ? 'eager':'lazy '),file,data.length,zip.length);
}
console.log(JSON.stringify(totals));
