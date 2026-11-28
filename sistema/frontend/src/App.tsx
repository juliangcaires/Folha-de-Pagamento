import { Navigate, Route, Routes } from "react-router-dom";
import { Protegida, rotaInicial, useAuth } from "./auth/AuthContext";
import { CompetenciaProvider } from "./competencia/CompetenciaContext";
import { AppLayout } from "./layout/AppLayout";
import Usuarios from "./pages/admin/Usuarios";
import NaoEncontrada from "./pages/NaoEncontrada";
import CadastroCrud from "./pages/cadastros/CadastroCrud";
import { cfgBeneficios, cfgCargos, cfgConvencoes, cfgEmpresas, cfgRubricas } from "./pages/cadastros/configs";
import TabelasLegais from "./pages/cadastros/TabelasLegais";
import Ficha from "./pages/colaboradores/Ficha";
import Lista from "./pages/colaboradores/Lista";
import { AbaContrato, AbaDados } from "./pages/colaboradores/abas1";
import { AbaAfastamentos, AbaBeneficios, AbaDependentes, AbaEstabilidades, AbaPensao } from "./pages/colaboradores/abas2";
import { AbaHistorico } from "./pages/colaboradores/Historico";
import Auditoria from "./pages/admin/Auditoria";
import Login from "./pages/login/Login";
import Calculo from "./pages/folha/Calculo";
import Competencia from "./pages/folha/Competencia";
import Dashboard from "./pages/folha/Dashboard";
import Documentos from "./pages/folha/Documentos";
import Certificado from "./pages/admin/Certificado";
import Integracoes from "./pages/integracoes/Integracoes";
import Transmissoes from "./pages/integracoes/Transmissoes";
import Relatorios from "./pages/folha/Relatorios";
import Analise from "./pages/solicitacoes/Analise";
import Atestados from "./pages/portal/Atestados";
import Ferias from "./pages/portal/Ferias";
import Holerites from "./pages/portal/Holerites";
import MeusDados from "./pages/portal/MeusDados";
import Portal from "./pages/portal/Portal";

function Inicio() {
  const { usuario } = useAuth();
  if (!usuario) return <Navigate to="/login" replace />;
  if (usuario.perfil !== "ANALISTA") return <Navigate to={rotaInicial(usuario.perfil)} replace />;
  return <Dashboard />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protegida><CompetenciaProvider><AppLayout /></CompetenciaProvider></Protegida>}>
        <Route index element={<Inicio />} />
        <Route path="admin/usuarios" element={<Protegida perfis={["ADMINISTRADOR"]}><Usuarios /></Protegida>} />
        <Route path="admin/certificado" element={<Protegida perfis={["ADMINISTRADOR"]}><Certificado /></Protegida>} />
        <Route path="admin/auditoria" element={<Protegida perfis={["ADMINISTRADOR"]}><Auditoria /></Protegida>} />
        <Route path="portal" element={<Protegida portal><Portal /></Protegida>} />
        <Route path="portal/holerites" element={<Protegida portal><Holerites /></Protegida>} />
        <Route path="portal/ferias" element={<Protegida portal><Ferias /></Protegida>} />
        <Route path="portal/atestados" element={<Protegida portal><Atestados /></Protegida>} />
        <Route path="portal/meus-dados" element={<Protegida portal><MeusDados /></Protegida>} />
        <Route path="solicitacoes" element={<Protegida perfis={["ANALISTA"]}><Analise /></Protegida>} />
        <Route path="colaboradores" element={<Protegida perfis={["ANALISTA"]}><Lista /></Protegida>} />
        <Route path="colaboradores/:id" element={<Protegida perfis={["ANALISTA"]}><Ficha /></Protegida>}>
          <Route index element={<Navigate to="dados" replace />} />
          <Route path="dados" element={<AbaDados />} />
          <Route path="contrato" element={<AbaContrato />} />
          <Route path="dependentes" element={<AbaDependentes />} />
          <Route path="historico" element={<AbaHistorico />} />
          <Route path="pensao" element={<AbaPensao />} />
          <Route path="beneficios" element={<AbaBeneficios />} />
          <Route path="afastamentos" element={<AbaAfastamentos />} />
          <Route path="estabilidades" element={<AbaEstabilidades />} />
        </Route>
        <Route path="cadastros/empresas" element={<Protegida perfis={["ANALISTA"]}><CadastroCrud cfg={cfgEmpresas} /></Protegida>} />
        <Route path="cadastros/cargos" element={<Protegida perfis={["ANALISTA"]}><CadastroCrud cfg={cfgCargos} /></Protegida>} />
        <Route path="cadastros/convencoes" element={<Protegida perfis={["ANALISTA"]}><CadastroCrud cfg={cfgConvencoes} /></Protegida>} />
        <Route path="cadastros/rubricas" element={<Protegida perfis={["ANALISTA"]}><CadastroCrud cfg={cfgRubricas} /></Protegida>} />
        <Route path="cadastros/beneficios" element={<Protegida perfis={["ANALISTA"]}><CadastroCrud cfg={cfgBeneficios} /></Protegida>} />
        <Route path="cadastros/tabelas-legais" element={<Protegida perfis={["ANALISTA"]}><TabelasLegais /></Protegida>} />
        <Route path="competencia" element={<Protegida perfis={["ANALISTA"]}><Competencia /></Protegida>} />
        <Route path="documentos" element={<Protegida perfis={["ANALISTA"]}><Documentos /></Protegida>} />
        <Route path="relatorios" element={<Protegida perfis={["ANALISTA"]}><Relatorios /></Protegida>} />
        <Route path="transmissoes" element={<Protegida perfis={["ANALISTA"]}><Transmissoes /></Protegida>} />
        <Route path="integracoes" element={<Protegida perfis={["ANALISTA"]}><Integracoes /></Protegida>} />
        <Route path="calculo" element={<Protegida perfis={["ANALISTA"]}><Calculo /></Protegida>} />
        <Route path="*" element={<NaoEncontrada />} />
      </Route>
    </Routes>
  );
}
