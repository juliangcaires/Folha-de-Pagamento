import { useQuery } from "@tanstack/react-query";
import { createContext, ReactNode, useContext, useEffect, useMemo, useState } from "react";
import { CompetenciaResumo, folhaApi } from "../api/folha";
import { useAuth } from "../auth/AuthContext";
import { competenciaChave } from "../utils/formatar";

interface Ctx {
  competencias: CompetenciaResumo[];
  ativa: CompetenciaResumo | null;
  definir: (id: number) => void;
  carregando: boolean;
}

const Ctx_ = createContext<Ctx>({ competencias: [], ativa: null, definir: () => {}, carregando: false });
const CHAVE = "nexo_competencia";

/** Competência ativa da topbar: as telas de folha leem daqui. */
export function CompetenciaProvider({ children }: { children: ReactNode }) {
  const { usuario } = useAuth();
  const habilitado = usuario?.perfil === "ANALISTA";
  const q = useQuery({ queryKey: ["competencias"], queryFn: folhaApi.competencias, enabled: habilitado });
  const [id, setId] = useState<number | null>(() => {
    try { const v = localStorage.getItem(CHAVE); return v ? Number(v) : null; } catch { return null; }
  });

  const lista = useMemo(
    () => [...(q.data ?? [])].sort((a, b) => competenciaChave(b.mes_ano).localeCompare(competenciaChave(a.mes_ano)) || a.empresa.localeCompare(b.empresa)),
    [q.data],
  );
  const ativa = useMemo(() => {
    if (!lista.length) return null;
    return lista.find((c) => c.id_competencia === id)
      ?? lista.find((c) => c.status === "ABERTA")
      ?? lista[0];
  }, [lista, id]);

  useEffect(() => {
    if (ativa && ativa.id_competencia !== id) {
      try { localStorage.setItem(CHAVE, String(ativa.id_competencia)); } catch { /* ignore */ }
    }
  }, [ativa, id]);

  const valor = useMemo<Ctx>(() => ({
    competencias: lista, ativa, carregando: q.isLoading,
    definir: (novo) => { setId(novo); try { localStorage.setItem(CHAVE, String(novo)); } catch { /* ignore */ } },
  }), [lista, ativa, q.isLoading]);
  return <Ctx_.Provider value={valor}>{children}</Ctx_.Provider>;
}

export const useCompetencia = () => useContext(Ctx_);
