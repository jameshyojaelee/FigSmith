# RELEASE TEMPLATE — Populated by release.yml / release stamping from SHA256SUMS.txt.
# Do not install directly from git HEAD without stamping the SHA-256 digests below.
#
# Homebrew Cask template for FigSmith Desktop (macOS Apple Silicon + Intel).
# Companion Homebrew CLI Formula template (`class Figsmith < Formula`) is included
# in the `__END__` section below for `jameshyojaelee/homebrew-tap` (`Formula/figsmith.rb`).
#
# Release stamping & notarization checklist:
#   1. Replace `REPLACE_WITH_MACOS_ARM64_DMG_SHA256` and `REPLACE_WITH_MACOS_X64_DMG_SHA256`
#      with the exact digests from `SHA256SUMS.txt` attached to the tagged GitHub Release.
#   2. Sign with Developer ID Application + hardened runtime (`--options runtime --timestamp`).
#   3. Notarize & staple before publishing to `homebrew/cask`:
#        xcrun notarytool submit FigSmith-macOS-arm64.dmg --keychain-profile "AC_NOTARY" --wait
#        xcrun stapler staple FigSmith-macOS-arm64.dmg
#        xcrun stapler validate FigSmith-macOS-arm64.dmg
#   4. Verify Gatekeeper acceptance locally:
#        spctl --assess --type execute --verbose /Applications/FigSmith.app

cask "figsmith" do
  arch arm: "arm64", intel: "x64"

  version "0.4.0"

  on_arm do
    # Populated by release.yml / release stamping from SHA256SUMS.txt for GitHub Release v#{version}.
    sha256 "REPLACE_WITH_MACOS_ARM64_DMG_SHA256"
  end

  on_intel do
    # Populated by release.yml / release stamping from SHA256SUMS.txt for GitHub Release v#{version}.
    sha256 "REPLACE_WITH_MACOS_X64_DMG_SHA256"
  end

  url "https://github.com/jameshyojaelee/FigSmith/releases/download/v#{version}/FigSmith-macOS-#{arch}.dmg"
  name "FigSmith"
  desc "Local-first MIT biological schematic & multi-panel manuscript figure studio"
  homepage "https://github.com/jameshyojaelee/FigSmith"

  livecheck do
    url :url
    strategy :github_latest
  end

  depends_on macos: ">= :ventura"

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

    Verify the download SHA-256 digest against SHA256SUMS.txt before bypassing Gatekeeper:
      shasum -a 256 -c SHA256SUMS.txt --ignore-missing

    Verify code signature & Gatekeeper notarization after install:
      spctl --assess --type execute --verbose /Applications/FigSmith.app

    If macOS Gatekeeper flags a pre-notarization open-source build on first launch (after SHA-256 verification):
      1. Open System Settings -> Privacy & Security -> Click "Open Anyway", OR
      2. Remove the download quarantine attribute:
         xattr -cr /Applications/FigSmith.app
  EOS
end

__END__
# =============================================================================
# Companion Homebrew CLI Formula template (`Formula/figsmith.rb` in tap)
# Install standalone pure-Rust `figsmith` headless compiler + MCP server:
#   brew install jameshyojaelee/tap/figsmith
# =============================================================================
# class Figsmith < Formula
#   desc "Pure-Rust biological schematic compiler (`figsmith render`), Reviewer #2 auditor, and MCP server"
#   homepage "https://github.com/jameshyojaelee/FigSmith"
#   url "https://github.com/jameshyojaelee/FigSmith/archive/refs/tags/v0.4.0.tar.gz"
#   # Compute from the tagged GitHub source archive (`curl -sL <url> | shasum -a 256`;
#   # release `SHA256SUMS.txt` covers prebuilt release artifacts such as the macOS DMGs).
#   sha256 "REPLACE_WITH_RELEASE_TARBALL_SHA256"
#   license "MIT"
#   head "https://github.com/jameshyojaelee/FigSmith.git", branch: "main"
#
#   depends_on "rust" => :build
#
#   def install
#     system "cargo", "install", *std_cargo_args(path: "crates/figsmith-cli")
#   end
#
#   test do
#     assert_match version.to_s, shell_output("#{bin}/figsmith --version")
#     info = JSON.parse(shell_output("#{bin}/figsmith info --json"))
#     assert_equal "figsmith", info["name"]
#     assert_match "strict-audit", shell_output("#{bin}/figsmith render --help")
#   end
# end
