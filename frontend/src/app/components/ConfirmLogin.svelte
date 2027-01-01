<script lang="ts">
  import AppModal from "$/components/basic/AppModal.svelte";
  import { auth } from "../core/auth.svelte";
  import SignInForm from "./SignInForm.svelte";

  let modal = $state<AppModal>();
  let show = $state(false);
  let done = false;
  let answer: ((ok: boolean) => void) | null = null;

  $effect(() => {
    if (auth.asking && auth.asking !== answer) {
      answer = auth.asking;
      done = false;
      show = true;
    }
  });
  // erst nach dem Schließen antworten, sonst liegt ein folgender Dialog unter diesem
  const closed = () => {
    const a = answer;
    answer = null;
    a?.(done);
  };
  const finish = async (action: Promise<void>) => {
    await action;
    done = true;
    modal?.hide();
  };
</script>

{#if show}
  <AppModal bind:this={modal} bind:show title="Bitte bestätigen" onClose={closed} size="sm">
    <p class="small text-secondary">Diese Aktion braucht eine kurze Bestätigung, dass du es bist.</p>
    <SignInForm
      withName={false} label="Bestätigen"
      onPasskey={() => finish(auth.confirmPasskey())}
      onPassword={(_, password, code) => finish(auth.confirmPassword(password, code))} />
  </AppModal>
{/if}
