from transformers import pipeline

p = pipeline("sentiment-analysis", model="cardiffnlp/twitter-xlm-roberta-base-sentiment")
for text in ["Service nul, je suis déçu", "Merci, le support est parfait", "خدمة ممتازة"]:
    print(text, "->", p(text))