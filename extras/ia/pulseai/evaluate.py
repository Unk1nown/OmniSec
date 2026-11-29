"""Pruebas de regresión para cualquier perfil activo de PulseAI."""
import argparse
from chat import load_model, reply
from profiles import get_profile, profiles

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile',default='cybersecurity-3.1',choices=profiles().keys())
    args=parser.parse_args(); spec=get_profile(args.profile)
    checks=spec.get('checks',[])
    if not checks:
        print('Este perfil no tiene pruebas definidas.'); return
    model,tokenizer,spec=load_model(args.profile); passed=0
    for check in checks:
        answer=reply(model,tokenizer,check['prompt'],spec,[])
        ok=all(term.lower() in answer.lower() for term in check['must_include'])
        passed+=ok
        print(('✓' if ok else '✗')+f' {check["prompt"]}: {answer}')
    print(f'\nResultado: {passed}/{len(checks)} pruebas correctas.')
    raise SystemExit(0 if passed==len(checks) else 1)

if __name__=='__main__': main()
