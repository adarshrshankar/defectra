import { Client } from "@gradio/client";
import fs from "fs";

async function run() {
  try {
    const client = await Client.connect("http://127.0.0.1:7860/");
    const response = await client.predict("/predict_code", [
      "int main(){ return 0; }"
    ]);
    fs.writeFileSync('out.txt', JSON.stringify(response, null, 2), 'utf-8');
  } catch (err) {
    fs.writeFileSync('out.txt', "Error: " + err, 'utf-8');
  }
}
run();
