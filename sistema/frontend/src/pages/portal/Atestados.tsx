import { useQuery } from "@tanstack/react-query";
import { FileText, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { abrirArquivo } from "../../api/http";
import { portalApi } from "../../api/portal";
import { useToast } from "../../components/Toast";
import { Card, ErroCarga, StatusBadge, Vazio } from "../../components/ui";
import { mensagemErro } from "../../components/form";
import { PageHeader } from "../../layout/AppLayout";
import { dataBR } from "../../utils/formatar";
import { FormAtestado } from "./Formularios";

export default function Atestados() {
  const toast = useToast();
  const q = useQuery({ queryKey: ["portal-atestados"], queryFn: portalApi.meusAtestados });
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (arquivo && arquivo.type.startsWith("image/")) { const u = URL.createObjectURL(arquivo); setUrl(u); return () => URL.revokeObjectURL(u); }
    setUrl(null);
  }, [arquivo]);
  if (q.isError) return <ErroCarga erro={q.error} onTentar={() => q.refetch()} />;
  return (
    <>
      <PageHeader trilha={["Autoatendimento", "Atestados médicos"]} titulo="Atestados médicos" subtitulo="Envie documentos e acompanhe a análise com segurança e privacidade." />
      <div className="mb-6 flex items-start gap-3 rounded-xl border border-brand-200 bg-brand-50 px-5 py-4"><ShieldCheck className="mt-0.5 h-5 w-5 text-brand-600" />
        <div><p className="font-semibold">Seus documentos de saúde são confidenciais.</p><p className="text-sm text-ink-soft">Somente profissionais autorizados do RH podem consultar o conteúdo. O envio fica registrado no seu histórico.</p></div></div>
      <div className="mb-6 grid items-start gap-6 xl:grid-cols-[1.2fr_1fr]">
        <Card titulo="Novo atestado" subtitulo="Confira o arquivo e os dados antes de enviar."><div className="mt-4"><FormAtestado onPreview={setArquivo} /></div></Card>
        <Card titulo="Pré-visualização do anexo" subtitulo={arquivo ? arquivo.name : "Nenhum arquivo selecionado"}>
          <div className="mt-4 grid min-h-[220px] place-items-center rounded-xl border border-line bg-surface/60 p-4 text-center">
            {url ? <img src={url} alt="Pré-visualização do atestado" className="max-h-64 rounded-lg" /> : arquivo ? (
              <div><FileText className="mx-auto h-10 w-10 text-ink-muted" /><p className="mt-2 text-sm font-semibold">{arquivo.name}</p><p className="sub">Conteúdo protegido · visível apenas ao RH autorizado</p></div>
            ) : <p className="sub">Anexe um PDF, JPG ou PNG para ver a prévia aqui.</p>}
          </div>
        </Card>
      </div>
      <Card titulo="Atestados enviados" corpoClasse="p-0 pt-2">
        {q.data?.length === 0 ? <Vazio titulo="Nenhum atestado enviado" /> : (
          <ul>{q.data?.map((x) => (
            <li key={x.id_solicitacao} className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3 first:border-0">
              <div><p className="text-sm font-semibold">{dataBR(x.data_inicio)} a {dataBR(x.data_fim)} · {x.dias} dia(s)</p><p className="sub">Enviado em {dataBR(x.data_solicitacao)}{x.observacao && x.status !== "REPROVADA" ? ` · ${x.observacao}` : ""}</p>
                {x.status === "REPROVADA" && x.observacao && <p className="mt-1 text-xs text-danger-fg">Motivo: {x.observacao}</p>}</div>
              <div className="flex items-center gap-4"><button className="btn-link" onClick={() => abrirArquivo("portal", `/solicitacoes/${x.id_solicitacao}/arquivo`).catch((e) => toast.erro(mensagemErro(e)))}>Ver anexo</button>
                <StatusBadge status={x.status} rotulo={x.status === "PENDENTE" ? "Aguardando análise" : undefined} /></div>
            </li>))}</ul>)}
      </Card>
    </>
  );
}
