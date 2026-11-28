import { useQueryClient } from "@tanstack/react-query";
import { useCompetencia } from "../competencia/CompetenciaContext";

/** Atalho para recarregar tudo que depende da competência (lista da topbar, detalhe, eventos, holerites, validação). */
export function useRecarregarFolha() {
  const qc = useQueryClient();
  return () => {
    ["competencias", "competencia", "eventos", "holerites", "validacao", "dashboard", "holerite"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  };
}

export function useCompetenciaAtiva() {
  const { ativa } = useCompetencia();
  return { ativa, fechada: ativa?.status === "FECHADA", aberta: ativa?.status === "ABERTA" };
}
