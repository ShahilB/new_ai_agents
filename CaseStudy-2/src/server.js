import { createApp } from "./app.js";
import { PORT } from "./config.js";

const server = createApp();

server.listen(PORT, () => {
  console.log(`Banking support agent listening on http://localhost:${PORT}`);
});
