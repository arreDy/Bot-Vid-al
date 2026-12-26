# Welcome Roles Bot

Bot Discord autonome pour les messages de bienvenue et l’attribution de rôles par réaction, questionnaire ou âge du compte. Il ne dépend ni d’une IA ni de l’API Mistral.

## Prérequis

- Docker Engine et le plugin Docker Compose sur la VM.
- Une application Discord avec un bot.
- Les intentions **Server Members** et **Message Content** activées dans le Discord Developer Portal.
- Les permissions du bot pour lire les salons, envoyer des messages, lire l’historique et gérer les rôles.
- Un rôle de bot assez haut dans la hiérarchie pour pouvoir attribuer les rôles configurés.

Le conteneur n’expose aucun port : il utilise uniquement des connexions sortantes vers Discord.

## Lancement sur la VM

```bash
cd welcome-roles-bot
cp .env.example .env
```

Renseigne `DISCORD_BOT_TOKEN` dans `.env`, sans committer ce fichier, puis :

```bash
docker compose up -d --build
docker compose logs -f
```

La configuration est dans `config/roles.json` et l’état persistant dans `data/bot.sqlite`. Ces deux dossiers sont montés dans le conteneur.

## Configuration

La configuration initiale ne contient aucun rôle et n’attribue donc rien automatiquement. Exemple de règle :

```json
{
  "welcome_message": "Bienvenue {member} sur {guild} !",
  "welcome_channel_id": null,
  "roles": [
    {
      "role_id": "123456789012345678",
      "name": "Joueur",
      "rules": [
        {
          "type": "reaction",
          "message_id": "234567890123456789",
          "emoji": "🎮"
        },
        {
          "type": "questionnaire",
          "question": "Joues-tu à des jeux vidéo ?",
          "answer": "oui"
        },
        {
          "type": "automatic",
          "account_age_days_min": 7
        }
      ]
    }
  ]
}
```

`{member}` est remplacé par la mention du membre, `{user}` par son pseudo et `{guild}` par le nom du serveur. Si `welcome_channel_id` est nul, le salon système du serveur est utilisé.

Les réponses du questionnaire ignorent la casse et les espaces superflus. Une règle correspondante suffit à attribuer le rôle. Le questionnaire est envoyé en message privé ; `/onboarding` permet de le reprendre ou de le réinitialiser avec `reset:true`.

La configuration est relue à chaque événement. `/config reload` permet aussi de la valider immédiatement, et `docker compose restart` recharge le processus.

## Commandes Discord

Les commandes `/welcome`, `/welcome-channel` et `/roles ...` sont réservées aux administrateurs. `/roleadd` et `/rolerm` nécessitent la permission **Manage Roles**.

- `/welcome [message]`
- `/welcome-channel @salon`
- `/roleadd @user @role`
- `/rolerm @user @role`
- `/roles list`
- `/roles add-reaction`
- `/roles add-questionnaire`
- `/roles add-automatic`
- `/roles remove`
- `/config reload`
- `/onboarding`

Les commandes `/roles add-*` enregistrent immédiatement la règle dans `config/roles.json`.

## Tests locaux

```bash
cd welcome-roles-bot
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
python -m unittest discover -s tests -v
```

Les tests n’utilisent pas de vrai serveur Discord et ne modifient aucun rôle.
