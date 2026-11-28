/** Formatação de moeda, datas e competência (pt-BR). Datas ISO são tratadas como texto, sem fuso. */

export const MESES_ABREV = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
export const MESES_LONGOS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro",
  "Outubro", "Novembro", "Dezembro"];

/** 1234.5 -> "R$ 1.234,50" */
export function moeda(valor: number | string | null | undefined): string {
  if (valor === null || valor === undefined || valor === "") return "—";
  const n = typeof valor === "string" ? Number(valor) : valor;
  if (Number.isNaN(n)) return "—";
  const negativo = n < 0;
  const txt = Math.abs(n).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${negativo ? "-" : ""}R$ ${txt}`;
}

/** 1234.5 -> "1.234,50" (sem o símbolo) */
export function numero(valor: number | string | null | undefined, casas = 2): string {
  if (valor === null || valor === undefined || valor === "") return "—";
  const n = typeof valor === "string" ? Number(valor) : valor;
  if (Number.isNaN(n)) return "—";
  return n.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
}

/** "2026-11-05" -> "05/11/2026" */
export function dataBR(iso: string | null | undefined): string {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : iso;
}

/** "2026-11-05T09:18:00" -> "05/11/2026 às 09:18" */
export function dataHoraBR(iso: string | null | undefined): string {
  if (!iso) return "—";
  const m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(iso);
  return m ? `${m[3]}/${m[2]}/${m[1]} às ${m[4]}:${m[5]}` : dataBR(iso);
}

/** "11/2026" -> "Nov/2026" */
export function competenciaCurta(mesAno: string | null | undefined): string {
  const m = /^(\d{2})\/(\d{4})$/.exec(mesAno ?? "");
  return m ? `${MESES_ABREV[Number(m[1]) - 1]}/${m[2]}` : (mesAno ?? "—");
}

/** "11/2026" -> "Novembro / 2026" */
export function competenciaLonga(mesAno: string | null | undefined): string {
  const m = /^(\d{2})\/(\d{4})$/.exec(mesAno ?? "");
  return m ? `${MESES_LONGOS[Number(m[1]) - 1]} / ${m[2]}` : (mesAno ?? "—");
}

/** "11/2026" -> "2026-11" (útil para ordenar) */
export function competenciaChave(mesAno: string): string {
  const [m, a] = mesAno.split("/");
  return `${a}-${m}`;
}

/** Soma dias a uma data ISO (sem fuso). */
export function somarDias(iso: string, dias: number): string {
  const [a, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(a, m - 1, d + dias));
  return dt.toISOString().slice(0, 10);
}

/** Dias corridos entre duas datas ISO, contando os dois extremos. */
export function diasEntre(inicio: string, fim: string): number {
  const [a1, m1, d1] = inicio.split("-").map(Number);
  const [a2, m2, d2] = fim.split("-").map(Number);
  return Math.round((Date.UTC(a2, m2 - 1, d2) - Date.UTC(a1, m1 - 1, d1)) / 86400000) + 1;
}

export function hojeISO(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** Tempo entre duas datas ISO: "2 anos e 8 meses". */
export function tempoDeEmpresa(inicio: string, fim?: string | null): string {
  const [a1, m1, d1] = inicio.split("-").map(Number);
  const f = fim ?? hojeISO();
  const [a2, m2, d2] = f.split("-").map(Number);
  let meses = (a2 - a1) * 12 + (m2 - m1) - (d2 < d1 ? 1 : 0);
  if (meses < 0) meses = 0;
  const anos = Math.floor(meses / 12);
  const resto = meses % 12;
  const partes = [];
  if (anos) partes.push(`${anos} ${anos === 1 ? "ano" : "anos"}`);
  if (resto || !anos) partes.push(`${resto} ${resto === 1 ? "mês" : "meses"}`);
  return partes.join(" e ");
}
