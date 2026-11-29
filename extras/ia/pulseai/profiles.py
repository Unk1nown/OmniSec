import json
import os

BASE=os.path.dirname(__file__)

def profiles():
    with open(os.path.join(BASE,'profiles.json'),encoding='utf8') as handle:
        return json.load(handle)

def get_profile(name):
    catalog=profiles()
    if name not in catalog:
        available=', '.join(catalog)
        raise ValueError(f'Perfil desconocido: {name}. Disponibles: {available}')
    return catalog[name]

def paths(name):
    root=os.path.join(BASE,'artifacts','profiles',name)
    return {
        'root':root,
        'model':os.path.join(root,'model.pt'),
        'vocab':os.path.join(root,'vocab.json'),
        'score':os.path.join(root,'score.json'),
        'candidate':os.path.join(BASE,'artifacts','candidates',name)
    }
