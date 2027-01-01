<script lang="ts">
  import AuthCard from "../components/AuthCard.svelte";
  import SignInForm from "../components/SignInForm.svelte";
  import { auth } from "../core/auth.svelte";
</script>

{#if auth.state?.setup_needed}
  <AuthCard title="WaidLabel einrichten">
    <p>Es gibt noch keinen Zugang. Der erste wird auf dem Server angelegt, damit das niemand anderes tun kann:</p>
    <pre class="border rounded p-2"><code>waidlabel login-link</code></pre>
    <p class="mb-0 small text-secondary">Im WaidLabel-Container als root ausführen und den angezeigten Link hier im Browser öffnen. Vorhandene Daten bleiben erhalten.</p>
  </AuthCard>
{:else}
  <AuthCard title="Anmelden">
    <SignInForm label="Anmelden" onPasskey={auth.loginPasskey} onPassword={auth.loginPassword} />
  </AuthCard>
{/if}
