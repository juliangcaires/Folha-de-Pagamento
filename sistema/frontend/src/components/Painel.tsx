import { X } from "lucide-react";
import { ReactNode, useEffect } from "react";

function useEsc(ativo: boolean, fechar: () => void) {
  useEffect(() => {
    if (!ativo) return;
    const h = (e: KeyboardEvent) => e.key === "Escape" && fechar();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [ativo, fechar]);
}

/** Painel lateral (formulários de cadastro). */
export function Drawer({ aberto, titulo, subtitulo, onFechar, children, rodape, largura = "max-w-lg" }: {
  aberto: boolean; titulo: string; subtitulo?: string; onFechar: () => void; children: ReactNode; rodape?: ReactNode; largura?: string;
}) {
  useEsc(aberto, onFechar);
  if (!aberto) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-navy-950/40" onClick={onFechar} aria-hidden />
      <aside role="dialog" aria-modal="true" aria-label={titulo} className={`relative flex h-full w-full ${largura} flex-col bg-white shadow-pop`}>
        <header className="flex items-start justify-between border-b border-line px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-ink">{titulo}</h2>
            {subtitulo && <p className="sub mt-0.5">{subtitulo}</p>}
          </div>
          <button onClick={onFechar} aria-label="Fechar painel" className="rounded-md p-1 text-ink-muted hover:bg-surface"><X className="h-5 w-5" /></button>
        </header>
        <div className="flex-1 overflow-y-auto px-6 py-5">{children}</div>
        {rodape && <footer className="flex justify-end gap-2 border-t border-line px-6 py-3.5">{rodape}</footer>}
      </aside>
    </div>
  );
}

export function Modal({ aberto, titulo, onFechar, children, rodape, largura = "max-w-md" }: {
  aberto: boolean; titulo: string; onFechar: () => void; children: ReactNode; rodape?: ReactNode; largura?: string;
}) {
  useEsc(aberto, onFechar);
  if (!aberto) return null;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center p-4">
      <div className="absolute inset-0 bg-navy-950/40" onClick={onFechar} aria-hidden />
      <div role="dialog" aria-modal="true" aria-label={titulo} className={`relative w-full ${largura} rounded-2xl bg-white shadow-pop`}>
        <header className="flex items-center justify-between px-6 pt-5">
          <h2 className="text-base font-semibold text-ink">{titulo}</h2>
          <button onClick={onFechar} aria-label="Fechar" className="rounded-md p-1 text-ink-muted hover:bg-surface"><X className="h-5 w-5" /></button>
        </header>
        <div className="max-h-[70vh] overflow-y-auto px-6 py-4 text-sm text-ink-soft">{children}</div>
        {rodape && <footer className="flex justify-end gap-2 px-6 pb-5">{rodape}</footer>}
      </div>
    </div>
  );
}

export function Confirmar({ aberto, titulo, texto, confirmar = "Confirmar", perigo, carregando, onConfirmar, onCancelar }: {
  aberto: boolean; titulo: string; texto: ReactNode; confirmar?: string; perigo?: boolean; carregando?: boolean;
  onConfirmar: () => void; onCancelar: () => void;
}) {
  return (
    <Modal aberto={aberto} titulo={titulo} onFechar={onCancelar}
      rodape={<>
        <button className="btn-secundario" onClick={onCancelar} disabled={carregando}>Cancelar</button>
        <button className={perigo ? "btn-perigo" : "btn-primario"} onClick={onConfirmar} disabled={carregando}>{carregando ? "Aguarde…" : confirmar}</button>
      </>}>
      {texto}
    </Modal>
  );
}
