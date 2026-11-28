import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, FileText, X } from "lucide-react";
import { useState } from "react";
import { abrirArquivo } from "../../api/http";
import { portalApi, Solicitacao } from "../../api/portal";
import { Confirmar, Modal } from "../../components/Painel";
import { Paginacao, Tabela } from "../../components/Tabela";
import { useToast } from "../../components/Toast";
import { Card, Dado, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR, dataHoraBR } from "../../utils/formatar";

export default function Analise() {
  const qc = useQueryClient();
  const toast = useToast();
  const [status, setStatus] = useState("PENDENTE");
  const [tipo, setTipo] = useState("");
  const [pagina, setPagina] = useState(1);
  const [sel, setSel] = useState<number | null>(null);
  const [aprovar, setAprovar] = useState(false);
  const [reprovar, setReprovar] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [erroMotivo, setErroMotivo] = useState("");

  const lista = useQuery({ queryKey: ["solicitacoes", status, tipo, pagina], queryFn: () => portalApi.solicitacoes({ status, tipo, pagina, tamanho: 12 }) });
  const det = useQuery({ queryKey: ["solicitacao", sel], queryFn: () => portalApi.solicitacao(sel!), enabled: !!sel });
  const x: Solicitacao | undefined = det.data;
  const depois = () => { ["solicitacoes", "solicitacao", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); };
  const decidir = useMutation({
    mutationFn: (d: { decisao: "APROVAR" | "REPROVAR"; observacao?: string }) => portalApi.analisar(sel!, d),
    onSuccess: (r) => { toast.sucesso(r.status === "APROVADA" ? (r.afastamento_criado ? "Solicitação aprovada e afastamento registrado." : "Solicitação aprovada.") : "Solicitação reprovada."); depois(); setAprovar(false); setReprovar(false); setMotivo(""); },
    onError: (e) => { toast.erro(mensagemErro(e)); setAprovar(false); },
  });
  const verAnexo = () => x && abrirArquivo("portal", `/solicitacoes/${x.id_solicitacao}/arquivo`).catch((e) => toast.erro(mensagemErro(e)));

  return (
    <>
      <PageHeader trilha={["Workspace", "Analisar solicitações"]} titulo="Analisar solicitações" subtitulo="Aprove ou reprove as férias e os atestados enviados pelos colaboradores no portal." />
      <div className="grid items-start gap-6 xl:grid-cols-[1.3fr_1fr]">
        <Card corpoClasse="p-0">
          <div className="flex flex-wrap gap-3 border-b border-line p-4">
            <select className="input w-auto" aria-label="Situação" value={status} onChange={(e) => { setStatus(e.target.value); setPagina(1); setSel(null); }}>
              <option value="PENDENTE">Pendentes</option><option value="">Todas</option><option value="APROVADA">Aprovadas</option><option value="REPROVADA">Reprovadas</option></select>
            <select className="input w-auto" aria-label="Tipo" value={tipo} onChange={(e) => { setTipo(e.target.value); setPagina(1); }}>
              <option value="">Férias e atestados</option><option value="FERIAS">Férias</option><option value="ATESTADO">Atestados</option></select>
          </div>
          {lista.isError ? <ErroCarga erro={lista.error} onTentar={() => lista.refetch()} /> : (
            <>
              <Tabela<Solicitacao> carregando={lista.isLoading} linhas={lista.data?.itens} chaveLinha={(s) => s.id_solicitacao} onLinha={(s) => setSel(s.id_solicitacao)} selecionada={(s) => s.id_solicitacao === sel}
                vazio={<Vazio titulo={status === "PENDENTE" ? "Nenhuma solicitação pendente" : "Nenhuma solicitação encontrada"} texto="As solicitações enviadas pelos colaboradores aparecem aqui." />}
                colunas={[
                  { chave: "c", titulo: "Colaborador", render: (s) => <><b>{s.colaborador}</b><span className="block text-xs text-ink-muted">{s.cargo}</span></> },
                  { chave: "t", titulo: "Tipo", render: (s) => s.tipo_rotulo }, { chave: "p", titulo: "Período", render: (s) => `${dataBR(s.data_inicio)} a ${dataBR(s.data_fim)}` },
                  { chave: "d", titulo: "Dias", alinhar: "right", render: (s) => s.dias },
                  { chave: "a", titulo: "Anexo", render: (s) => (s.tem_anexo ? <FileText className="h-4 w-4 text-ink-muted" aria-label="Possui anexo" /> : "—") },
                  { chave: "s", titulo: "Situação", render: (s) => <StatusBadge status={s.status} /> },
                ]} />
              {lista.data && <Paginacao pagina={lista.data.pagina} paginas={lista.data.paginas} total={lista.data.total} onMudar={setPagina} />}
            </>
          )}
        </Card>

        <Card titulo={x ? `${x.tipo_rotulo} · ${x.colaborador}` : "Detalhe da solicitação"} acoes={x && <StatusBadge status={x.status} />}>
          {!x ? <Vazio titulo="Selecione uma solicitação" texto="Veja o período, o anexo e decida." /> : (
            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <Dado rotulo="Cargo">{x.cargo}</Dado><Dado rotulo="Solicitada em">{dataBR(x.data_solicitacao)}</Dado>
                <Dado rotulo="Período">{dataBR(x.data_inicio)} a {dataBR(x.data_fim)}</Dado><Dado rotulo="Dias">{x.dias}{x.abono_pecuniario ? " + abono pecuniário" : ""}</Dado>
              </div>
              {x.tipo === "ATESTADO" && <button className="btn-secundario" disabled={!x.tem_anexo} onClick={verAnexo}><FileText className="h-4 w-4" /> Ver anexo (acesso registrado)</button>}
              {x.observacao && <Dado rotulo={x.status === "REPROVADA" ? "Motivo da reprovação" : "Observação"}>{x.observacao}</Dado>}
              {x.status !== "PENDENTE" && <p className="sub">Analisada por {x.analista ?? "—"} em {dataHoraBR(x.data_analise)}.</p>}
              {x.conflitos && x.conflitos.length > 0 && (
                <div className="rounded-lg bg-danger-bg px-3 py-3 text-sm text-danger-fg" role="alert"><p className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" /> Conflito de período</p>
                  <p className="mt-1">O período coincide com {x.conflitos.map((c) => `${c.tipo.toLowerCase().replace(/_/g, " ")} (${dataBR(c.data_inicio)} a ${c.data_fim ? dataBR(c.data_fim) : "em aberto"})`).join("; ")}. A aprovação não é permitida: reprove informando o motivo.</p></div>
              )}
              {x.status === "PENDENTE" && (
                <div className="flex gap-2 border-t border-line pt-4">
                  <button className="btn-primario" disabled={!!x.conflitos?.length} title={x.conflitos?.length ? "Há conflito de período" : undefined} onClick={() => setAprovar(true)}><Check className="h-4 w-4" /> Aprovar</button>
                  <button className="btn-perigo" onClick={() => { setMotivo(""); setErroMotivo(""); setReprovar(true); }}><X className="h-4 w-4" /> Reprovar</button>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
      <Confirmar aberto={aprovar} titulo="Aprovar solicitação" confirmar="Aprovar" carregando={decidir.isPending} onCancelar={() => setAprovar(false)} onConfirmar={() => decidir.mutate({ decisao: "APROVAR" })}
        texto={<>Ao aprovar, {x?.tipo === "FERIAS" ? "as férias" : "o afastamento"} de <b>{x?.colaborador}</b> ({x && `${dataBR(x.data_inicio)} a ${dataBR(x.data_fim)}`}) ficam registrados no cadastro do colaborador.</>} />
      <Modal aberto={reprovar} titulo="Reprovar solicitação" onFechar={() => setReprovar(false)}
        rodape={<><button className="btn-secundario" onClick={() => setReprovar(false)}>Cancelar</button>
          <button className="btn-perigo" disabled={decidir.isPending} onClick={() => { if (!motivo.trim()) { setErroMotivo("A reprovação exige o motivo."); return; } decidir.mutate({ decisao: "REPROVAR", observacao: motivo.trim() }); }}>Reprovar</button></>}>
        <label className="rotulo" htmlFor="motivo">Motivo da reprovação *</label>
        <textarea id="motivo" rows={3} maxLength={200} className={`input ${erroMotivo ? "input-erro" : ""}`} value={motivo} onChange={(e) => { setMotivo(e.target.value); setErroMotivo(""); }} />
        {erroMotivo && <p className="mt-1 text-xs text-danger-fg" role="alert">{erroMotivo}</p>}
        <p className="sub mt-2">O colaborador verá este motivo no portal.</p>
      </Modal>
    </>
  );
}
