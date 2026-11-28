import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Cada serviço FastAPI tem a sua porta (plano, seção 3.2). O front usa um único host: /api/<serviço>.
const servicos: Record<string, number> = {
  auth: 8001, cadastro: 8002, folha: 8003, portal: 8004, documentos: 8005, integracao: 8006, auditoria: 8007,
};
const proxy = Object.fromEntries(
  Object.entries(servicos).map(([nome, porta]) => [
    `/api/${nome}`,
    { target: `http://127.0.0.1:${porta}`, changeOrigin: true, xfwd: true },
  ]),
);

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  test: { environment: "node", include: ["src/**/*.test.ts"] },
});
