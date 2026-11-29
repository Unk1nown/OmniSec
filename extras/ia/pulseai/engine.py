import torch

def generate(model, tokenizer, message, limit=10000000, on_token=None):
    """Genera una respuesta exclusivamente con el modelo local."""
    prefix=[tokenizer.bos_id,tokenizer.human_id,*tokenizer.encode(message),tokenizer.assistant_id]
    prefix=prefix[-model.block_size:]
    ids=torch.tensor([prefix],dtype=torch.long)
    output=[]
    with torch.no_grad():
        for _ in range(limit):
            logits,_=model(ids)
            next_id=int(torch.argmax(logits[0,-1]).item())
            if next_id==tokenizer.eos_id or next_id in (tokenizer.pad_id,tokenizer.human_id,tokenizer.assistant_id,tokenizer.bos_id):
                break
            output.append(next_id)
            ids=torch.cat([ids,torch.tensor([[next_id]],dtype=torch.long)],dim=1)
            if on_token: on_token()
            if ids.shape[1]>=model.block_size: break
    return tokenizer.decode(output) or '...'
