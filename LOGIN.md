# Login do zap (Google)

O login guarda os temas e as curtidas na conta Google da pessoa, para aparecerem em qualquer aparelho.
Ele usa o Firebase (grátis no plano Spark). Enquanto `config.js` tiver `window.ZAP_FIREBASE = null`, o botão não aparece.

1. Em https://console.firebase.google.com crie um projeto (pode desligar o Google Analytics).
2. **Authentication → Sign-in method → Google → Ativar**.
3. **Authentication → Settings → Authorized domains → Add domain:** `pan-data.github.io`
4. **Firestore Database → Create database** (modo produção) e, em **Rules**, cole:

   ```
   rules_version = '2';
   service cloud.firestore {
     match /databases/{database}/documents {
       match /users/{uid} {
         allow read, write: if request.auth != null && request.auth.uid == uid;
       }
     }
   }
   ```
5. **Configurações do projeto → Seus apps → Web (</>)**, registre o app e copie o `firebaseConfig`.
6. Cole em `config.js`: `window.ZAP_FIREBASE = { apiKey: "...", authDomain: "...", projectId: "...", appId: "..." };`

A chave `apiKey` do Firebase pode ficar pública: quem protege os dados são as regras do passo 4.
