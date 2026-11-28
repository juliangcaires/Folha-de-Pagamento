import { ChevronLeft, ChevronRight } from "lucide-react";
import { ReactNode } from "react";
import { Carregando, Vazio } from "./ui";

export interface Coluna<T> {
  chave: string;
  titulo: string;
  render?: (linha: T) => ReactNode;
  alinhar?: "right" | "center";
  classe?: string;
}

export function Tabela<T>({ colunas, linhas, carregando, vazio, onLinha, selecionada, chaveLinha, rodape }: {
  colunas: Coluna<T>[]; linhas: T[] | undefined; carregando?: boolean; vazio?: ReactNode; onLinha?: (l: T) => void;
  selecionada?: (l: T) => boolean; chaveLinha: (l: T) => string | number; rodape?: ReactNode;
}) {
  if (carregando) return <Carregando />;
  if (!linhas || linhas.length === 0) return <>{vazio ?? <Vazio titulo="Nenhum registro encontrado" />}</>;
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-max border-collapse">
        <thead>
          <tr>
            {colunas.map((c) => (
              <th key={c.chave} scope="col" className={`th ${c.alinhar === "right" ? "text-right" : c.alinhar === "center" ? "text-center" : ""}`}>{c.titulo}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {linhas.map((l) => (
            <tr key={chaveLinha(l)} onClick={onLinha ? () => onLinha(l) : undefined}
              className={`tr-linha ${onLinha ? "cursor-pointer" : ""} ${selecionada?.(l) ? "bg-info-bg/50 shadow-[inset_3px_0_0_#0b7a57]" : ""}`}>
              {colunas.map((c) => (
                <td key={c.chave} className={`td ${c.alinhar === "right" ? "text-right tabular-nums" : c.alinhar === "center" ? "text-center" : ""} ${c.classe ?? ""}`}>
                  {c.render ? c.render(l) : String((l as Record<string, unknown>)[c.chave] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        {rodape}
      </table>
    </div>
  );
}

export function Paginacao({ pagina, paginas, total, onMudar }: { pagina: number; paginas: number; total: number; onMudar: (p: number) => void }) {
  if (total === 0) return null;
  return (
    <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-ink-muted">
      <span>{total} {total === 1 ? "registro" : "registros"}</span>
      <div className="flex items-center gap-2">
        <button className="btn-secundario px-2 py-1" disabled={pagina <= 1} onClick={() => onMudar(pagina - 1)} aria-label="Página anterior"><ChevronLeft className="h-4 w-4" /></button>
        <span>Página {pagina} de {paginas}</span>
        <button className="btn-secundario px-2 py-1" disabled={pagina >= paginas} onClick={() => onMudar(pagina + 1)} aria-label="Próxima página"><ChevronRight className="h-4 w-4" /></button>
      </div>
    </div>
  );
}
