import torch
import app

model, tokenizer = app.load_model()

def get_class(code):
    tokens = tokenizer(code, max_length=512, padding="max_length", truncation=True, return_tensors="pt")
    graph = app.Batch.from_data_list([app.create_ast_graph(code, 200)]).to(app.DEVICE)
    input_ids = tokens["input_ids"].to(app.DEVICE)
    attn_mask = tokens["attention_mask"].to(app.DEVICE)
    with torch.no_grad():
        logits = model(input_ids, attn_mask, graph)
        return app.CLASS_NAMES[logits.argmax(1).item()]

c_default = """#include <iostream>
using namespace std;

int main() {
    int arr[5] = {10, 20, 30, 40, 50};
    int* ptr = arr;

    for (int i = 0; i <= 5; i++) {
        cout << *(ptr + i) << endl;
    }

    return 0;
}"""

c_clean = """#include <iostream>
int main() {
    std::cout << "Hello World";
    return 0;
}"""

print("default UI code:", get_class(c_default))
print("very clean code:", get_class(c_clean))
