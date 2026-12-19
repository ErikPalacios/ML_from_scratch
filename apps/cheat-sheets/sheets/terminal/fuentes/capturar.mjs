// Corre cada ejemplo de content.json de verdad y guarda lo que imprime en salidas.json: la hoja no inventa ninguna salida.
//
//   node capturar.mjs --kit <carpeta del kit de Entreno con mundo/ ya generado> [--solo id1,id2]
//
// Dos máquinas:
//   - mac: esta Mac, con zsh -f y un entorno limpio (PATH = /usr/bin:/bin:/usr/sbin:/sbin y, al final, /opt/homebrew/bin
//     solo para uv): find, grep, du, stat, sed y xargs son los de macOS (BSD), como en la Mac de quien practica.
//   - gnu: un contenedor de Ubuntu 24.04 (Dockerfile.gnu: jq y python3 de apt), con bash: lo mismo que WSL2 con Ubuntu.
// Cada ejemplo corre en una copia nueva del mundo (así los que crean o borran archivos no se pisan), parado en su raíz.
// La salida junta stdout y stderr en el orden en que salen, como en tu terminal, y guarda el código de salida.
//
// Campos de un ejemplo: id, cmd (o cmd_mac y cmd_gnu), donde ("mundo" o "kit"), solo ("mac" para lo que solo corre
// en la Mac: uv y pandas), zsh_interactivo (en la Mac, sin interactive_comments, como cuando tecleas en la terminal).
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, rmSync, existsSync, cpSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : undefined; };
const KIT = opt('--kit') && resolve(opt('--kit'));
if (!KIT || !existsSync(join(KIT, 'mundo', '.listo'))) { console.error('falta --kit <kit con mundo/ generado> (uv run entreno mundo)'); process.exit(2); }
const SOLO = opt('--solo') ? new Set(opt('--solo').split(',')) : null;
const IMAGEN = 'hoja-terminal-gnu';

// todos los ejemplos del contenido, en orden
const C = JSON.parse(readFileSync(join(HERE, 'content.json'), 'utf8'));
const EJ = [];
(function walk(x) {
  if (Array.isArray(x)) return x.forEach(walk);
  if (x && typeof x === 'object') {
    if (typeof x.id === 'string' && (x.cmd || x.cmd_mac)) EJ.push(x);
    Object.values(x).forEach(walk);
  }
})(C);
const ids = new Set();
for (const e of EJ) { if (ids.has(e.id)) throw new Error('id repetido: ' + e.id); ids.add(e.id); }
const TODOS = EJ.filter((e) => !SOLO || SOLO.has(e.id));

const OUT = join(HERE, 'salidas.json');
const prev = existsSync(OUT) ? JSON.parse(readFileSync(OUT, 'utf8')) : { salidas: {} };
const sh = (cmd, a, o = {}) => spawnSync(cmd, a, { encoding: 'utf8', maxBuffer: 64 << 20, ...o });

// ---------------------------------------------------------------- versiones (van al pie de la hoja)
const v1 = (r) => (r.stdout || r.stderr || '').split('\n')[0].trim();
const LIMPIO = ['-i', 'PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin', 'LANG=en_US.UTF-8', 'TERM=dumb'];
const versiones = {
  mac: {
    macos: sh('sw_vers', ['-productVersion']).stdout.trim(),
    zsh: v1(sh('/bin/zsh', ['--version'])),
    grep: v1(sh('/usr/bin/grep', ['--version'])),
    jq: v1(sh('/usr/bin/jq', ['--version'])),
    uv: v1(sh('/opt/homebrew/bin/uv', ['--version'])),
    python: v1(sh(join(KIT, '.venv/bin/python'), ['--version'])),
  },
};
const g = sh('docker', ['run', '--rm', IMAGEN, 'bash', '-c', '. /etc/os-release; echo "$PRETTY_NAME"; bash --version | head -1; find --version | head -1; grep --version | head -1; ls --version | head -1; jq --version; python3 --version']);
if (g.status !== 0) { console.error(g.stderr); throw new Error(`no corre el contenedor ${IMAGEN}: docker build -t ${IMAGEN} -f Dockerfile.gnu .`); }
const gl = g.stdout.trim().split('\n');
versiones.gnu = { ubuntu: gl[0], bash: gl[1], findutils: gl[2], grep: gl[3], coreutils: gl[4], jq: gl[5], python: gl[6] };

// ---------------------------------------------------------------- la Mac
const tmp = mkdtempSync(join(tmpdir(), 'hoja-terminal-'));
const salidas = { ...prev.salidas };
for (const e of TODOS) {
  const cmd = e.cmd_mac || e.cmd;
  let cwd;
  if (e.donde === 'kit') cwd = KIT; // solo lectura
  else { cwd = join(tmp, 'mac-' + e.id); cpSync(join(KIT, 'mundo'), cwd, { recursive: true }); }
  const env = [...LIMPIO, `HOME=${tmp}`];
  if (/\bpython\b/.test(cmd)) env[1] = `PATH=${join(KIT, '.venv/bin')}:/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin`;
  let r;
  if (e.zsh_interactivo) {
    // Como al teclear: una zsh interactiva que lee de la entrada (con -c, zsh acepta los comentarios siempre).
    // Las marcas separan la salida del comando del ruido del prompt.
    const guion = ['PS1=""; PS2=""; RPS1=""; PROMPT_EOL_MARK=""; unsetopt zle prompt_cr prompt_sp', 'print -n "<<INICIO>>"', cmd, 'print -n "<<FIN $?>>"', 'exit', ''].join('\n');
    const z = sh('/bin/sh', ['-c', 'exec "$@" 2>&1', 'sh', '/usr/bin/env', ...env, '/bin/zsh', '-f', '-i'], { cwd, input: guion });
    const todo = z.stdout || '';
    const mm = todo.match(/<<INICIO>>([\s\S]*)<<FIN (\d+)>>/);
    if (!mm) throw new Error(`${e.id}: no salió la salida de la zsh interactiva:\n${todo}`);
    r = { stdout: mm[1], status: Number(mm[2]) };
  } else r = sh('/usr/bin/env', [...env, '/bin/zsh', '-f', '-c', `{ ${cmd}\n} 2>&1`], { cwd });
  salidas[e.id] = { ...(salidas[e.id] || {}), mac: { cmd, out: r.stdout, code: r.status } };
  if (e.solo === 'mac') delete salidas[e.id].gnu;
}

// ---------------------------------------------------------------- Ubuntu (GNU), todo en un solo contenedor
const gnuEj = TODOS.filter((e) => e.solo !== 'mac');
const w = join(tmp, 'gnu');
mkdirSync(join(w, 'ej'), { recursive: true });
mkdirSync(join(w, 'out'), { recursive: true });
cpSync(join(KIT, 'mundo'), join(w, 'mundo'), { recursive: true });
mkdirSync(join(w, 'kit'));
for (const f of ['pyproject.toml', 'uv.lock']) cpSync(join(KIT, f), join(w, 'kit', f));
gnuEj.forEach((e, i) => writeFileSync(join(w, 'ej', `${String(i).padStart(3, '0')}__${e.id}__${e.donde === 'kit' ? 'kit' : 'mundo'}.sh`), (e.cmd_gnu || e.cmd) + '\n'));
const driver = `
set -u
export LANG=C.UTF-8 HOME=/root
for f in /w/ej/*.sh; do
  base=$(basename "$f" .sh); donde=\${base##*__}; id=\${base#*__}; id=\${id%__*}
  rm -rf /tmp/a
  if [ "$donde" = kit ]; then cp -r /w/kit /tmp/a; else cp -r /w/mundo /tmp/a; fi
  cd /tmp/a
  { bash "$f"; } > "/w/out/$id.txt" 2>&1; echo $? > "/w/out/$id.code"
done`;
const d = sh('docker', ['run', '--rm', '-v', `${w}:/w`, IMAGEN, 'bash', '-c', driver]);
if (d.status !== 0) { console.error(d.stdout, d.stderr); throw new Error('falló el contenedor'); }
for (const e of gnuEj) {
  const out = readFileSync(join(w, 'out', `${e.id}.txt`), 'utf8');
  const code = Number(readFileSync(join(w, 'out', `${e.id}.code`), 'utf8').trim());
  salidas[e.id] = { ...(salidas[e.id] || {}), gnu: { cmd: e.cmd_gnu || e.cmd, out, code } };
}
rmSync(tmp, { recursive: true, force: true });

// ---------------------------------------------------------------- guardar y avisar
for (const k of Object.keys(salidas)) if (!ids.has(k)) delete salidas[k];
const hoy = new Date(); const fecha = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}-${String(hoy.getDate()).padStart(2, '0')}`; // la fecha local
writeFileSync(OUT, JSON.stringify({ fecha, versiones, salidas }, null, 1) + '\n');
const tmpRe = /hoja-terminal-|\/private\/var\/folders|\/tmp\/a\b/;
let difieren = 0;
for (const e of TODOS) {
  const s = salidas[e.id];
  const m = s.mac, gg = s.gnu;
  if (tmpRe.test(m.out) || (gg && tmpRe.test(gg.out))) console.log(`AVISO ${e.id}: la salida trae una ruta temporal`);
  if (gg && (m.out !== gg.out || m.code !== gg.code)) difieren++;
  if (!m.out.trim() && !(gg && gg.out.trim())) console.log(`AVISO ${e.id}: no imprimió nada`);
}
console.log(`${TODOS.length} ejemplos corridos (${gnuEj.length} también en Ubuntu); ${difieren} con salida distinta en la Mac y en Ubuntu → ${OUT}`);
