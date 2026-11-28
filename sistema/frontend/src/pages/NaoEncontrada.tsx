import { Compass } from "lucide-react";
import { Link } from "react-router-dom";
import { rotaInicial, useAuth } from "../auth/AuthContext";
import { Card, Vazio } from "../components/ui";
import { PageHeader } from "../layout/AppLayout";

export default function NaoEncontrada() {
  const { usuario } = useAuth();
  return (
    <>
      <PageHeader trilha={["Workspace", "Página não encontrada"]} titulo="Página não encontrada" />
      <Card><Vazio icone={<Compass className="h-5 w-5" />} titulo="Não encontramos esta página" texto="O endereço pode estar incorreto ou a tela não está disponível para o seu perfil."
        acao={<Link to={usuario ? rotaInicial(usuario.perfil) : "/login"} className="btn-primario mt-2">Ir para o início</Link>} /></Card>
    </>
  );
}
