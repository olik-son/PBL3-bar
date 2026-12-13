import {resolve} from "node:path";
import {defineConfig} from "vite";

export default defineConfig({
  server: {host: "localhost", port: 8080, strictPort: true, open: "/klient/?podglad=1"},
  build: {
    rolldownOptions: {
      input: {klient: resolve("klient/index.html"), bar: resolve("bar/index.html")}
    }
  }
});
