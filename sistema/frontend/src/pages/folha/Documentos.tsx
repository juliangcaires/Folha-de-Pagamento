import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileCheck2, FileDown, Receipt } from "lucide-react";
import { useState } from "react";
import { documentosApi, Guia } from "../../api/documentos";
import { abrirArquivo } from "../../api/http";
import { useCompetencia } from "../../competencia/CompetenciaContext";
import { useToast } from "../../components/Toast";
import { Badge, Card, ErroCarga, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { competenciaLonga, dataBR, moeda } from "../../utils/formatar";

const GUIAS: { tipo: Guia["tipo"]; nome: string; ajuda: string }[] = [
  { tipo: "INSS", nome: "INSS", ajuda: "INSS retido + 20% patronal sobre a base" },
  { tipo: "FGTS", nome: "FGTS", ajuda: "8% sobre a base do FGTS" },
  { tipo: "IRRF", nome: "IRRF", ajuda: "Imposto retido na fonte" },
];

export default function Documentos() {
  const { ativa } = useCompetencia();
  const toast = useToast();
  const qc = useQueryClient();
  const id = ativa?.id_competencia ?? 0;
  const fechada = ativa?.status === "FECHADA";
  const [colab, setColab] = useState("");
  const [ano, setAno] = useState(String(new Date().getFullYear()));
  const cols = useQuery({ queryKey: ["doc-colaboradores", id], queryFn: () => documentosApi.colaboradores(id), enabled: !!id });
  const guias = useQuery({ queryKey: ["guias", id], queryFn: () => documentosApi.guias(id), enabled: !!id });
  const escolhido = cols.data?.find((c) => String(c.id_colaborador) === colab);
  const dica = !fechada ? "A emissão só é permitida para competências com a folha fechada." : undefined;
  const abrir = (caminho: string) => abrirArquivo("documentos", caminho).then(() => toast.sucesso("Documento gerado.")).catch((e) => toast.erro(mensagemErro(e)));

  const gerar = useMutation({
    mutationFn: (tipo: string) => documentosApi.gerarGuia(id, tipo),
    onSuccess: (g) => { toast.sucesso(`Guia de ${g.tipo} gerada: ${moeda(g.valor)}.`); qc.invalidateQueries({ queryKey: ["guias", id] }); },
    onError: (e) => toast.erro(mensagemErro(e)),
  });

  if (!ativa) return <><PageHeader trilha={["Relatórios & Guias", "Documentos e guias"]} titulo="Documentos e guias" /><Card><Vazio titulo="Nenhuma competência" /></Card></>;
  return (
    <>
      <PageHeader trilha={["Relatórios & Guias", "Documentos e guias"]} titulo="Documentos e guias" subtitulo={`Competência ${competenciaLonga(ativa.mes_ano)} · ${ativa.empresa}`} />
      {!fechada && <div className="mb-6 rounded-xl bg-warn-bg px-5 py-3 text-sm text-warn-fg" role="status">A competência está <b>aberta</b>. Holerites, documentos e guias só podem ser emitidos depois do fechamento da folha.</div>}
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <Card titulo="Emitir holerite e documentos legais" subtitulo="Escolha o colaborador e o documento. Cada emissão fica registrada na auditoria.">
          <div className="mt-4 space-y-4">
            <div><label className="rotulo" htmlFor="doc-colab">Colaborador</label>
              <select id="doc-colab" className="input" value={colab} onChange={(e) => setColab(e.target.value)}>
                <option value="">Selecione…</option>{cols.data?.map((c) => <option key={c.id_colaborador} value={c.id_colaborador}>{c.nome}{c.situacao === "DESLIGADO" ? " (desligado)" : ""}</option>)}</select>
              {cols.data?.length === 0 && <p className="sub mt-1">Nenhum holerite calculado nesta competência.</p>}</div>
            <div className="grid gap-3 sm:grid-cols-2">
              <button className="btn-secundario justify-start" disabled={!fechada || !colab} title={dica} onClick={() => abrir(`/competencias/${id}/holerites/${colab}/pdf`)}><FileCheck2 className="h-4 w-4" /> Holerite (PDF)</button>
              <button className="btn-secundario justify-start" disabled={!fechada || !escolhido?.tem_ferias} title={dica ?? (escolhido && !escolhido.tem_ferias ? "Este colaborador não tem férias registradas" : undefined)} onClick={() => abrir(`/competencias/${id}/recibo-ferias/${colab}/pdf`)}><FileDown className="h-4 w-4" /> Recibo de férias</button>
              <button className="btn-secundario justify-start" disabled={!escolhido || escolhido.situacao !== "DESLIGADO"} title={escolhido && escolhido.situacao !== "DESLIGADO" ? "Disponível só para colaborador desligado" : undefined} onClick={() => abrir(`/colaboradores/${colab}/trct/pdf`)}><FileDown className="h-4 w-4" /> Termo de rescisão</button>
              <div className="flex gap-2"><input aria-label="Ano do informe" className="input w-24" inputMode="numeric" value={ano} onChange={(e) => setAno(e.target.value)} />
                <button className="btn-secundario flex-1 justify-start" disabled={!colab} onClick={() => abrir(`/colaboradores/${colab}/informe-rendimentos/pdf?ano=${ano}`)}><FileDown className="h-4 w-4" /> Informe</button></div>
            </div>
          </div>
        </Card>
        <Card titulo="Guias de recolhimento" subtitulo="Os valores vêm dos holerites da competência. Vencimento: dia 20 do mês seguinte.">
          {guias.isError ? <ErroCarga erro={guias.error} /> : (
            <ul className="mt-4 space-y-3">
              {GUIAS.map((g) => {
                const existente = guias.data?.find((x) => x.tipo === g.tipo);
                return (
                  <li key={g.tipo} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line p-4">
                    <div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-lg bg-info-bg text-info-fg"><Receipt className="h-4 w-4" /></span>
                      <div><p className="font-semibold">{g.nome}</p><p className="sub">{existente ? `Vence em ${dataBR(existente.vencimento)}` : g.ajuda}</p></div></div>
                    {existente ? (
                      <div className="flex items-center gap-4"><b className="tabular-nums">{moeda(existente.valor)}</b><Badge tom="ok">Gerada</Badge>
                        <button className="btn-link" onClick={() => abrir(`/guias/${existente.id_guia}/pdf`)}>Ver PDF</button></div>
                    ) : <button className="btn-primario" disabled={!fechada || gerar.isPending} title={dica} onClick={() => gerar.mutate(g.tipo)}>Gerar guia</button>}
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
