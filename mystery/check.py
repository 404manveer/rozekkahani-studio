import json,sys; from validate_retention import check as r, correction; from validate_scene import check as s; from validate_style import check as style
def problems(st):
    try: return r(st)+style(st)+([] if st.get("custom") else s(st))          # a hand-animated special does not use the scene language
    except Exception as e: return [("FORMAT",f"the story file is malformed: {type(e).__name__}: {e}")]
if __name__=="__main__":
    bad=0
    for p in sys.argv[1:]: F=problems(json.load(open(p,encoding="utf-8"))); print(p,"PASS" if not F else correction(F)); bad+=bool(F)
    sys.exit(bad>0)

