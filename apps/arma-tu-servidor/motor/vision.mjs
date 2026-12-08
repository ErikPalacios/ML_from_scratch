// «¿Qué servidor necesito?», la tarea de visión en cámaras (docs/plan-calculadora-servidor.md, secciones 3 y 3.1): de
// las cámaras al escalón. Sin DOM y sin node:fs; lo llama motor/dimensionar.mjs con las tablas horneadas (T.vision,
// de content/calculadora/vision.json: cada número con su hecho, su fuente y su fecha).
//
//   vision(T, R, r, L, fuenteDe) → { k: la carga, escalones }   (la regla de selección la aplica dimensionar)
//
// Lo que se cuida (sección 3.1):
//   - La resolución de la cámara no es la entrada del modelo: el cuadro se reescala a 640. La resolución pesa en el
//     decodificador (NVDEC), en la red y en la grabación; lo que multiplica la inferencia es el tiling (SAHI).
//   - Se decodifican TODOS los cuadros que manda la cámara (H.264 y H.265 guardan diferencias entre cuadros), aunque se
//     analicen 5 por segundo.
//   - La capacidad de inferencia con lotes es la tabla de DeepStream solo donde NVIDIA dice el modelo (YOLOv8s en
//     dGPU); el tamaño (n a x) la escala con la proporción de los ms de la T4. Donde no, el PISO: los ms por imagen de
//     Ultralytics a batch 1 (latencia; con lotes rinde más). MLPerf no mide YOLO: es cruce, no fuente.
//   - El tracker NvDCF cuesta lo que separan las dos columnas de DeepStream (sin tracker / con NvDCF) del mismo equipo.
//   - Latencia por cuadro = decodificar + esperar a que se llene el lote (hasta un intervalo de cuadro) + inferir el
//     lote (+ el tracker). Sin la espera del lote sale optimista.
//   - Grabar: almacenamiento = bitrate × cámaras × días. La red: bitrate × cámaras contra el enlace de la planta.
//   - Solo entran los equipos con medición publicada; los demás salen «sin medición».

const PIX = { '1080p': [1920, 1080], '4k': [3840, 2160] };

// las teselas de SAHI de un cuadro w × h, con teselas de s y traslape o; SAHI agrega el cuadro completo si hay más de una
export function teselas(w, h, s, o, completo) {
  const paso = s * (1 - o);
  const nx = Math.max(1, Math.ceil((w - s * o) / paso)), ny = Math.max(1, Math.ceil((h - s * o) / paso));
  return { nx, ny, n: nx * ny + (completo && nx * ny > 1 ? 1 : 0) };
}

// el bitrate de una cámara: H.264 1080p con la referencia de FPS más cercana por arriba (Fortinet), × la proporción de
// H.265 (Axis) y de 4K (Meraki)
export function bitrate(V, codec, res, fps) {
  const B = V.bitrate;
  const ref = B.h264.find((x) => x.fps >= fps) || B.h264[B.h264.length - 1];
  const base = ref.mbps * (fps > ref.fps ? fps / ref.fps : 1);
  const k265 = codec === 'h265' ? B.k265 : 1, k4 = res === '4k' ? B.k4 : 1;
  return { mbps: base * k265 * k4, ref, base, k265, k4 };
}

export function vision(T, R, r, L, fuenteDe) {
  const V = T.vision;
  const [w, h] = PIX[R.resolucion] || PIX['1080p'];
  const vh = (id) => ({ tipo: 'hecho', hecho: id, url: (V.hechos.find((x) => x.id === id) || {}).fuente || null });
  const tam = V.tamanos.includes(R.modelo_v) ? R.modelo_v : 's';
  const sigue = R.tarea_v === 'seguir';

  // ---------------------------------------------------------------- la carga
  const k = { tarea: 'vision', camaras: R.camaras, w, h, fps_cam: R.fps_cam, fps: Math.min(R.fps, R.fps_cam), codec: R.codec, tam };
  L.cta('v_reescala', 'k_px = (w × h) ÷ s²', { w, h, s: V.entrada }, (w * h) / (V.entrada * V.entrada), '', vh(V.entrada_hecho));
  // decodificar: todos los cuadros de la cámara, en cuadros 1080p (un cuadro 4K pesa 4)
  k.px1080 = (w * h) / (1920 * 1080);
  k.decod = L.cta('v_decod', 'D = N_cam × f_cam × (w × h) ÷ (1920 × 1080)', { N_cam: R.camaras, f_cam: R.fps_cam, w, h }, R.camaras * R.fps_cam * k.px1080, '', fuenteDe('fps_cam'));
  // las teselas (objetos chicos): cuántas veces corre el modelo por cuadro
  k.teselas = 1;
  if (R.tiling) {
    const t = teselas(w, h, V.entrada, V.sahi.traslape, V.sahi.completo);
    const base = 'n_t = ⌈(w − s × o) ÷ (s × (1 − o))⌉ × ⌈(h − s × o) ÷ (s × (1 − o))⌉';
    k.teselas = L.cta('v_teselas', t.nx * t.ny > 1 && V.sahi.completo ? `${base} + 1` : base, { w, h, s: V.entrada, o: V.sahi.traslape }, t.n, '', vh(V.sahi.hecho));
  }
  // inferir: los cuadros que se analizan × las teselas
  k.inf = L.cta('v_inferencias', 'I = N_cam × f × n_t', { N_cam: R.camaras, f: k.fps, n_t: k.teselas }, R.camaras * k.fps * k.teselas, '', fuenteDe('fps'));
  // la red y la grabación
  const b = bitrate(V, R.codec, R.resolucion, R.fps_cam);
  k.bitrate = b.mbps;
  const bv = { b_ref: b.base };
  let bf = 'b = b_ref';
  if (b.k265 !== 1) { bf += ' × k_265'; bv.k_265 = b.k265; }
  if (b.k4 !== 1) { bf += ' × k_4K'; bv.k_4K = b.k4; }
  L.cta('v_bitrate', bf, bv, b.mbps, 'Mbps', vh(b.ref.hecho), { aviso: 'bitrate_escena' });
  k.red = L.cta('v_red', 'B = N_cam × b', { N_cam: R.camaras, b: b.mbps }, R.camaras * b.mbps, 'Mbps', vh(b.ref.hecho), { meta: R.red_mbps });
  if (R.grabar) k.disco_tb = L.cta('v_disco', 'S = B × 86,400 × d ÷ 8 ÷ 10⁶', { B: k.red, d: R.dias }, (k.red * 86400 * R.dias) / 8 / 1e6, 'TB', fuenteDe('dias'));

  // ---------------------------------------------------------------- un equipo (una Jetson o n GPUs iguales)
  const evalEquipo = (eqId, n, etiqueta) => {
    const E = V.equipos[eqId];
    const c = { equipo: E.tipo === 'jetson' ? E.jetson : undefined, gpu: E.gpu || undefined, gpus: n, copias: n, etiqueta, fallas: [], metricas: {}, sin_medicion: [], vision: { eq: eqId } };
    const x = c.vision;
    // el decodificador: los cuadros 1080p por segundo de todos sus motores NVDEC, × n
    const dec = E.nvdec && E.nvdec.fps[R.codec];
    if (!dec) { c.fallas.push({ filtro: 'medicion', porque: 'sin_nvdec' }); return c; }
    Object.assign(x, { dec_cap: dec * n, dec_motor: dec / E.nvdec.motores, motores: E.nvdec.motores, dec_hecho: E.nvdec.hecho[R.codec], dec_piso: E.nvdec.piso[R.codec], dec_desde_ds: /^ds71_/.test(E.nvdec.hecho[R.codec]) });
    c.metricas.decodificar = { valor: k.decod, meta: x.dec_cap, margen: 1 - k.decod / x.dec_cap };
    if (k.decod > x.dec_cap) c.fallas.push({ filtro: 'metas', porque: 'decodificar', valor: k.decod, meta: x.dec_cap });
    // la inferencia: DeepStream donde NVIDIA dice el modelo; si no, el piso de batch 1
    const t1 = E.piso ? E.piso.ms[tam] : null;
    if (t1) Object.assign(x, { ms_b1: t1, piso: (n * 1000) / t1, piso_hecho: E.piso.hecho[tam], precision: E.piso.precision });
    if (E.ds) {
      x.ds_hecho = E.ds.hecho;
      x.k_tracker = E.ds.fps_nvdcf / E.ds.fps;
      if (E.ds.tamano) {
        x.k_tam = V.t4_ms[E.ds.tamano] / V.t4_ms[tam];
        x.ds_fps = E.ds.fps;
        x.ds_cap = n * E.ds.fps * x.k_tam;
      } else x.ds_cruce = n * E.ds.fps;             // la Jetson: NVIDIA no dice el tamaño del YOLOv8; solo de cruce
    }
    let cap = x.ds_cap ?? x.piso;
    if (cap === undefined) { c.fallas.push({ filtro: 'medicion', porque: 'sin_inferencia' }); return c; }
    x.base = x.ds_cap !== undefined ? 'ds' : 'piso';
    if (sigue) { if (x.k_tracker) cap *= x.k_tracker; else c.sin_medicion.push('tracker'); }
    if (R.reid) c.sin_medicion.push('reid');
    if (x.base === 'ds') c.sin_medicion.push('tu_modelo');
    x.cap = cap;
    c.metricas.inferir = { valor: k.inf, meta: cap, margen: 1 - k.inf / cap };
    if (k.inf > cap) c.fallas.push({ filtro: 'metas', porque: 'inferir', valor: k.inf, meta: cap });
    // la latencia por cuadro (ms): decodificar + esperar el lote + inferir el lote (con el tracker, si se mide)
    const camGpu = Math.ceil(R.camaras / n), lote = camGpu * k.teselas;
    const tDec = (1000 / x.dec_motor) * k.px1080;
    const tLote = 1000 / k.fps;
    const tInf = (lote / (cap / n)) * 1000;
    Object.assign(x, { cam_gpu: camGpu, lote, t_dec: tDec, t_lote: tLote, t_inf: tInf, lat: tDec + tLote + tInf });
    c.metricas.latencia = { valor: x.lat, meta: R.latencia_ms, margen: 1 - x.lat / R.latencia_ms };
    if (x.lat > R.latencia_ms) c.fallas.push({ filtro: 'metas', porque: 'latencia', valor: x.lat, meta: R.latencia_ms });
    return c;
  };

  // ---------------------------------------------------------------- los escalones
  const sinMedicion = { descartado: 'sin_medicion_vision' };
  const escalones = {};
  // la Jetson: solo en el borde, una caja sola (N+1 la descarta), de la más barata a la más cara
  escalones.jetson = R.lugar !== 'borde' ? { descartado: 'solo_borde' } : R.caida === 'n1' ? { descartado: 'caja_sola' } : {
    configs: V.jetsons.map((id) => { const c = evalEquipo(id, 1, id); c.precio = V.equipos[id].precio_usd; return c; }).sort((a, b) => a.precio - b.precio),
  };
  escalones.compu = sinMedicion;
  escalones.unificada = sinMedicion;
  escalones.workstation = sinMedicion;
  // el servidor: 1 a 4 GPUs iguales, por precio (las que no tienen medición de inferencia salen una vez, «sin medición»)
  const Q = T.cuatro_u, cfgs = [];
  for (const id of V.servidor) {
    const E = V.equipos[id], g = T.gpus.gpus.find((x) => x.id === E.gpu);
    for (let n = 1; n <= Q.max; n++) {
      const c = evalEquipo(id, n, `${n}×${E.gpu}`);
      c.precio = n * (g ? g.compra_usd : 0) + Q.chasis_usd;
      if (c.fallas.some((f) => f.filtro === 'medicion')) { if (n === 1) cfgs.push(c); continue; }
      if (R.caida === 'n1') {
        // N+1: con una GPU caída, las que quedan deben aguantar la inferencia y el decodificador
        if (n < 2) c.fallas.push({ filtro: 'n1', porque: 'una_sola' });
        else {
          const capN1 = (c.vision.cap * (n - 1)) / n, decN1 = (c.vision.dec_cap * (n - 1)) / n;
          c.vision.cap_caida = capN1;
          if (k.inf > capN1 || k.decod > decN1) c.fallas.push({ filtro: 'n1', porque: 'capacidad_con_una_caida' });
        }
      }
      const wt = n * (g ? g.potencia_w : 0) + Q.resto_w, amp = wt / (Q.pared.v * Q.fp);
      c.luz = { w: wt, amp, cabe_pared: amp <= Q.regla * Q.pared.breaker, v: Q.pared.v, fp: Q.fp, regla: Q.regla, breaker: Q.pared.breaker, gpu_w: g ? g.potencia_w : 0, resto_w: Q.resto_w };
      if (!c.luz.cabe_pared && R.lugar === 'oficina') c.requisito = 'cuarto';
      cfgs.push(c);
    }
  }
  escalones['4u'] = { configs: cfgs.sort((a, b) => a.precio - b.precio || a.gpus - b.gpus) };
  escalones.escala = { descartado: 'vision_escala' };
  escalones.racks = { descartado: 'vision_escala' };
  return { k, escalones };
}
