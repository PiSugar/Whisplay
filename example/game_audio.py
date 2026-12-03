import os
import shutil
import subprocess


class GameAudio:
    """Play short game effects with SDL_mixer or the system ALSA player."""

    def __init__(self):
        self.sounds = {}
        self.players = []
        try:
            from pygame import mixer
            mixer.pre_init(22050, size=-16, channels=1)
            mixer.init()
        except (ImportError, RuntimeError, OSError):
            if not shutil.which("aplay"):
                raise RuntimeError("Game audio requires pygame.mixer or aplay")
            mixer = None
        self.mixer = mixer

    def load(self, name, path):
        self.sounds[name] = self.mixer.Sound(path) if self.mixer else path

    def play(self, name):
        sound = self.sounds.get(name)
        if sound is None:
            return
        if self.mixer:
            sound.play()
            return
        self.players = [p for p in self.players if p.poll() is None]
        if len(self.players) < 8:
            self.players.append(subprocess.Popen(
                ["aplay", "-q", "-D", os.environ.get("AUDIODEV", "default"), sound],
                stdin=subprocess.DEVNULL,
            ))

    def cleanup(self):
        if self.mixer:
            self.mixer.quit()
        for player in self.players:
            if player.poll() is None:
                player.terminate()
            player.wait()
        self.players.clear()
