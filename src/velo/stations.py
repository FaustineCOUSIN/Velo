import json
import re


def passage_liste(liste_dico, cle):
    """
    La fonction transforme un dictionnaire en liste de liste avec les valeurs des cles donnees en entree
    IN : list_dico, cle : une liste de dictionnaire, une liste de cle
    OUT : liste_renvoie : une liste de liste
    """
    liste_renvoie=[]
    for e in liste_dico:
        liste_renvoie.append([e[k] for k in cle if k in e])
        print (e)
    return liste_renvoie

def affichage(liste):
    """
    La fonction affiche les valeurs des listes (format passage_liste)
    IN : liste : une liste
    OUT : Rien
    """
    for e in liste:
        for i in range(len(e)):
            print(f"{e[i]}   ", end="")
        print("\n")

def recherche_chaine(modele, chaine2):
    """
    La fonction renvoie les chaines dans modele ou l'on retrouve la chaine chaine2 (ne regarde pas les majuscules)
    IN : modele, chaine2 : une liste de chaine de carateres, un chaine de caracteres
    OUT : une liste de chaines de caracteres
    """
    return [e for e in modele if re.search(chaine2, e[1], re.IGNORECASE)]

def recherche_flou(modele, chaine2):   #try avec un indice(%) de similarite
    """
    la fonction accepte ou non si la chaine peux aller dans la liste renvoye pour recherche_station (ne regarde pas les majuscules et accepte des caracteres en plus, ou en moins dans la chaine)
    IN : modele, chaine2 : une chaine de carateres, un chaine de caracteres
    OUT : un booleen
    """
    #print(f"chaine2 : {chaine2} - chaine2 : {modele}")
    if len(chaine2) == 0:
        return 1

    if len(modele) == 0:
        return 1
    elif modele[0].lower() == chaine2[0].lower():
        return recherche_flou(modele[1:], chaine2[1:])
    elif len(modele) > 1 and modele[1].lower() == chaine2[0].lower():
        return recherche_flou(modele[2:], chaine2[1:])
    elif len(chaine2)>1 and modele[0].lower() == chaine2[1].lower():
        return recherche_flou(modele[1:], chaine2[2:])
    else:
        return 0


def liste_station(acces):
    """
    La fonction affiche la liste des stations (ID et nom)
    IN : acces, une liste de dictionnaire
    OUT : Rien
    """
    with open(acces, "r") as fstation:
        data=json.load(fstation)
        affichage(passage_liste(data["data"]["stations"], ["station_id", "name"]))

def recherche_station(acces, entree):
    """
    La fonction affiche les stations qui ressemble a la recherche
    IN : acces, entree : une liste de dictionnaire, une chaine de caractere
    OUT : Rien
    """
    l_station_trouve=[]
    with open(acces, "r") as fstation:
        data=json.load(fstation)
        lstation=passage_liste(data["data"]["stations"], ["station_id", "name"])
        liste_tri1=recherche_chaine(lstation, entree)
        liste_tri2=[]
        for e in lstation:
            if e[1] not in liste_tri1:
                if recherche_flou(e[1], entree)==1:
                    liste_tri2.append(e)
        liste_retour=liste_tri1 + liste_tri2
        affichage(liste_retour)


