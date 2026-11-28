import { CheckCircle2, Info, X, XCircle } from "lucide-react";
import { createContext, ReactNode, useCallback, useContext, useMemo, useState } from "react";

type Tipo = "sucesso" | "erro" | "info";
interface Item { id: number; tipo: Tipo; texto: string }
interface Api { sucesso: (t: string) => void; erro: (t: string) => void; info: (t: string) => void }

const Ctx = createContext<Api | null>(null);
let seq = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [itens, setItens] = useState<Item[]>([]);
  const remover = useCallback((id: number) => setItens((l) => l.filter((i) => i.id !== id)), []);
  const adicionar = useCallback((tipo: Tipo, texto: string) => {
    const id = ++seq;
    setItens((l) => [...l, { id, tipo, texto }]);
    setTimeout(() => remover(id), tipo === "erro" ? 7000 : 4000);
  }, [remover]);
  const api = useMemo<Api>(() => ({
    sucesso: (t) => adicionar("sucesso", t), erro: (t) => adicionar("erro", t), info: (t) => adicionar("info", t),
  }), [adicionar]);

  return (
    <Ctx.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[100] flex w-[360px] max-w-[calc(100vw-2rem)] flex-col gap-2" aria-live="polite">
        {itens.map((i) => (
          <div key={i.id} role={i.tipo === "erro" ? "alert" : "status"}
            className="pointer-events-auto flex items-start gap-3 rounded-xl border border-line bg-white p-3.5 shadow-pop">
            {i.tipo === "sucesso" && <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" />}
            {i.tipo === "erro" && <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-danger-fg" />}
            {i.tipo === "info" && <Info className="mt-0.5 h-5 w-5 shrink-0 text-info-fg" />}
            <p className="flex-1 text-sm text-ink">{i.texto}</p>
            <button onClick={() => remover(i.id)} aria-label="Fechar" className="text-ink-faint hover:text-ink"><X className="h-4 w-4" /></button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast(): Api {
  const c = useContext(Ctx);
  if (!c) throw new Error("useToast fora do ToastProvider");
  return c;
}
