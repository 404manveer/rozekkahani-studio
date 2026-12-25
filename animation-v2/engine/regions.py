# Hand-marked regions on the 720x1280 tailor-shop picture (step-1 benchmark only; later these come from automatic masks).
CLOTHS = {
 "green":  dict(poly=[(140,262),(165,262),(176,290),(188,340),(198,420),(192,436),(163,442),(147,385),(141,300)], top=262, amp=8.0, phase=0.0),
 "orange": dict(poly=[(556,165),(600,165),(613,225),(603,290),(578,296),(552,284),(548,225)],          top=165, amp=10.0, phase=1.7),
 "blue":   dict(poly=[(612,168),(641,168),(646,230),(632,262),(613,250)],                              top=168, amp=8.0, phase=3.1),

 "tl_green": dict(poly=[(0,152),(30,158),(42,200),(58,232),(50,278),(12,268),(0,236)], top=152, amp=5.0, phase=2.2),
 "lamp":     dict(poly=[(560,350),(580,350),(614,452),(624,482),(598,490),(586,464),(556,372)], top=350, amp=6.0, phase=0.9),
}
# window glass (right edge of the picture); beams leave it toward lower-left
WINDOW = [(662,338),(720,325),(720,570),(668,560)]
