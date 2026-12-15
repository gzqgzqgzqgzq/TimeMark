import { createApp } from "vue";
import "./style.css";
import "./styles/shared-styles.css";
import "./styles/elder-shared.css";
import "./App.css";
import App from "./App.vue";
import { router } from "./router/index.js";

const app = createApp(App);
app.use(router);
app.mount("#app");