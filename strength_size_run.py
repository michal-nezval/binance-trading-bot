from rotation_data import panel
from rotation_run import load
from strength_plan import generate,OUT,UNIVERSES
from strength_replay import evaluate
from strength_size import variants,RULES


if __name__=="__main__":
    data=panel()
    plans=generate(data)
    books={(name,r):model for name in UNIVERSES for r,model in
           variants(plans[name,"fixed"],plans[name,"both"]).items()}
    evaluate(books,load(books,data,False),rules=RULES,folder=OUT/"size")
