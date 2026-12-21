cask "figsmith" do
  arch arm: "arm64", intel: "x64"

  version "0.1.0"

  on_arm do
    # Updated automatically from SHA256SUMS.txt on each tagged GitHub Release.
    sha256 :no_check
  end

  on_intel do
    # Updated automatically from SHA256SUMS.txt on each tagged GitHub Release.
    sha256 :no_check
  end

  url "https://github.com/jameshyojaelee/FigSmith/releases/download/v#{version}/FigSmith-macOS-#{arch}.dmg"
  name "FigSmith"
  desc "Local-first MIT biological schematic & multi-panel manuscript figure studio"
  homepage "https://github.com/jameshyojaelee/FigSmith"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on macos: ">= :monterey"

  app "FigSmith.app"

  zap trash: [
    "~/.figsmith",
    "~/Library/Application Support/org.figsmith.desktop",
    "~/Library/Caches/org.figsmith.desktop",
    "~/Library/Preferences/org.figsmith.desktop.plist",
    "~/Library/Saved Application State/org.figsmith.desktop.savedState",
  ]

  caveats <<~EOS
    FigSmith ships native macOS binaries for Apple Silicon (arm64) and Intel (x64)
    with zero unsigned Quick Look/Spotlight .appex plugins (Ruling R-08).

    If macOS Gatekeeper flags an unnotarized open-source build on first launch:
      1. Open System Settings -> Privacy & Security -> Click "Open Anyway", OR
      2. Remove the download quarantine attribute:
         xattr -cr /Applications/FigSmith.app
  EOS
end
