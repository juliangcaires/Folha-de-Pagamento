/** Máscaras de CPF, CNPJ e telefone, e utilidades de dígitos. */

export const apenasDigitos = (v: string | null | undefined): string => (v ?? "").replace(/\D/g, "");

export function mascaraCpf(v: string | null | undefined): string {
  const d = apenasDigitos(v).slice(0, 11);
  return d
    .replace(/^(\d{3})(\d)/, "$1.$2")
    .replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1-$2");
}

export function mascaraCnpj(v: string | null | undefined): string {
  const d = apenasDigitos(v).slice(0, 14);
  return d
    .replace(/^(\d{2})(\d)/, "$1.$2")
    .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
    .replace(/\.(\d{3})(\d)/, ".$1/$2")
    .replace(/(\d{4})(\d)/, "$1-$2");
}

export function mascaraTelefone(v: string | null | undefined): string {
  const d = apenasDigitos(v).slice(0, 11);
  if (d.length <= 2) return d.length ? `(${d}` : "";
  if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

/** Valida os dígitos verificadores do CPF (mesma regra do back-end). */
export function cpfValido(v: string | null | undefined): boolean {
  const c = apenasDigitos(v);
  if (c.length !== 11 || /^(\d)\1{10}$/.test(c)) return false;
  const dig = (base: string) => {
    const soma = [...base].reduce((s, n, i) => s + Number(n) * (base.length + 1 - i), 0);
    const r = (soma * 10) % 11;
    return r === 10 ? 0 : r;
  };
  return dig(c.slice(0, 9)) === Number(c[9]) && dig(c.slice(0, 10)) === Number(c[10]);
}

/** Valida os dígitos verificadores do CNPJ (mesma regra do back-end). */
export function cnpjValido(v: string | null | undefined): boolean {
  const c = apenasDigitos(v);
  if (c.length !== 14 || /^(\d)\1{13}$/.test(c)) return false;
  const pesos = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2];
  const dig = (base: string) => {
    const p = pesos.slice(-base.length);
    const r = [...base].reduce((s, n, i) => s + Number(n) * p[i], 0) % 11;
    return r < 2 ? 0 : 11 - r;
  };
  return dig(c.slice(0, 12)) === Number(c[12]) && dig(c.slice(0, 13)) === Number(c[13]);
}

/** "123.456.789-09" -> "***.456.789-**" (exibição reduzida) */
export function cpfOculto(v: string | null | undefined): string {
  const c = apenasDigitos(v);
  return c.length === 11 ? `***.${c.slice(3, 6)}.${c.slice(6, 9)}-**` : (v ?? "—");
}
