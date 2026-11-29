"""Entrena candidatos y solo promociona modelos que no regresan en las pruebas."""
import argparse
import json
import os
import random
import shutil
import torch
from tokenizer import WordTokenizer
from model import PulseTransformer
from engine import generate
from profiles import get_profile, paths, profiles

def load_pairs(path):
    pairs=[]; question=None
    with open(path,encoding='utf8') as handle:
        for raw in handle:
            line=raw.strip()
            if line.startswith('<human> '): question=line[8:]
            elif line.startswith('<assistant> ') and question is not None:
                pairs.append((question,line[12:])); question=None
    return pairs

def make_example(tokenizer, question, answer, block_size):
    sequence=[tokenizer.bos_id,tokenizer.human_id,*tokenizer.encode(question),tokenizer.assistant_id,*tokenizer.encode(answer),tokenizer.eos_id]
    if len(sequence)>block_size: sequence=sequence[:block_size-1]+[tokenizer.eos_id]
    source=sequence[:-1]; target=sequence[1:]
    target[:source.index(tokenizer.assistant_id)]=[-100]*source.index(tokenizer.assistant_id)
    return source,target

def collate(examples,pad_id):
    width=max(len(source) for source,_ in examples)
    inputs=torch.full((len(examples),width),pad_id,dtype=torch.long)
    targets=torch.full((len(examples),width),-100,dtype=torch.long)
    for row,(source,target) in enumerate(examples):
        inputs[row,:len(source)]=torch.tensor(source); targets[row,:len(target)]=torch.tensor(target)
    return inputs,targets

def evaluate(model,tokenizer,checks):
    model.eval(); results=[]
    for check in checks:
        answer=generate(model,tokenizer,check['prompt']).lower()
        required=[term.lower() for term in check['must_include']]
        results.append({'prompt':check['prompt'],'answer':answer,'passed':all(term in answer for term in required)})
    return sum(result['passed'] for result in results)/len(results),results

def read_score(path):
    if not os.path.exists(path): return -1.0,float('inf')
    with open(path,encoding='utf8') as handle:
        report=json.load(handle)
    return report.get('score',-1.0),report.get('loss',float('inf'))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile',default='basic-1.5',choices=profiles().keys())
    parser.add_argument('--epochs',type=int)
    parser.add_argument('--batch-size',type=int,default=16)
    parser.add_argument('--lr',type=float,default=1e-3)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--threads',type=int,default=10,help='Máximo de hilos CPU; se ajusta a los disponibles.')
    args=parser.parse_args()
    spec=get_profile(args.profile); profile_paths=paths(args.profile)
    if spec.get('backend') == 'ollama':
        raise SystemExit('Los perfiles Qwen usan un modelo base local y no se entrenan con train.py. Ejecuta: python evaluate.py --profile '+args.profile)
    available=os.cpu_count() or 1
    threads=max(1,args.threads)
    torch.set_num_threads(threads)
    try: torch.set_num_interop_threads(min(2,threads))
    except RuntimeError: pass
    print(f'Entrenamiento con {threads} hilo(s) de CPU (disponibles según el sistema: {available}).')
    random.seed(7); torch.manual_seed(7)
    pairs=[]
    for dataset in spec['datasets']: pairs.extend(load_pairs(dataset))
    if not pairs: raise ValueError('El perfil no tiene diálogos de entrenamiento.')
    tokenizer=WordTokenizer([text for pair in pairs for text in pair])
    config=spec['config']; examples=[make_example(tokenizer,*pair,config['block_size']) for pair in pairs]
    model=PulseTransformer(len(tokenizer.itos),**config)
    if args.resume and os.path.exists(profile_paths['model']):
        old=torch.load(profile_paths['model'],map_location='cpu',weights_only=True)
        if old.get('vocab_size')==len(tokenizer.itos): model.load_state_dict(old['model']); print('Continuando desde el modelo promovido.')
    optimizer=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=.01)
    epochs=args.epochs or spec['epochs']; loss_value=float('inf'); model.train()
    for epoch in range(1,epochs+1):
        random.shuffle(examples); total=0.; steps=0
        for start in range(0,len(examples),args.batch_size):
            inputs,targets=collate(examples[start:start+args.batch_size],tokenizer.pad_id)
            _,loss=model(inputs,targets); optimizer.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.0); optimizer.step(); total+=loss.item(); steps+=1
        loss_value=total/steps
        if epoch==1 or epoch%10==0 or epoch==epochs: print(f'epoch {epoch:03d}/{epochs} loss={loss_value:.4f}',flush=True)
    score,checks=evaluate(model,tokenizer,spec['checks']); previous_score,previous_loss=read_score(profile_paths['score'])
    report={'profile':args.profile,'score':score,'loss':loss_value,'checks':checks,'parameters':sum(p.numel() for p in model.parameters())}
    candidate=profile_paths['candidate']; os.makedirs(candidate,exist_ok=True)
    candidate_model=os.path.join(candidate,'model.pt'); candidate_vocab=os.path.join(candidate,'vocab.json')
    torch.save({'model':model.state_dict(),'vocab_size':len(tokenizer.itos),'config':config},candidate_model); tokenizer.save(candidate_vocab)
    # La batería de pruebas es el contrato de no regresión. La pérdida no es
    # comparable cuando se amplía el dataset, por lo que no bloquea una mejora
    # que conserva todas las conductas comprobadas.
    promote=score>=previous_score and score==1.0
    if promote:
        os.makedirs(profile_paths['root'],exist_ok=True); shutil.copy2(candidate_model,profile_paths['model']); shutil.copy2(candidate_vocab,profile_paths['vocab'])
        with open(profile_paths['score'],'w',encoding='utf8') as handle: json.dump(report,handle,ensure_ascii=False,indent=2)
        print(f'PROMOVIDO {spec["label"]}: pruebas {score:.0%}, pérdida {loss_value:.4f}.')
    else:
        print(f'Candidato retenido: pruebas {score:.0%}, pérdida {loss_value:.4f}; el modelo actual no retrocede.')
    for item in checks: print(('✓' if item['passed'] else '✗')+f' {item["prompt"]}: {item["answer"]}')

if __name__=='__main__': main()
