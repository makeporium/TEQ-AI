package citypulse.hadoop;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.LocalFileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.RawLocalFileSystem;
import org.apache.hadoop.fs.permission.FsAction;
import org.apache.hadoop.fs.permission.FsPermission;

/**
 * Pure-JVM Windows LocalFileSystem implementation for PySpark checkpoints and
 * state stores without external winutils.exe / NativeIO binaries.
 */
public class WinLocalFileSystem extends LocalFileSystem {
    public WinLocalFileSystem() {
        super(new WinRawLocalFileSystem());
    }

    public static class WinRawLocalFileSystem extends RawLocalFileSystem {
        private FileStatus toStatus(File f, Path p) {
            boolean isDir = f.isDirectory();
            FsPermission perm = isDir ? FsPermission.getDirDefault() : FsPermission.getFileDefault();
            Path qualified = p.makeQualified(this.getUri(), this.getWorkingDirectory());
            return new FileStatus(
                isDir ? 0L : f.length(),
                isDir,
                1,
                getDefaultBlockSize(qualified),
                f.lastModified(),
                f.lastModified(),
                perm,
                System.getProperty("user.name", "user"),
                "users",
                qualified
            );
        }

        @Override
        public FileStatus getFileStatus(Path f) throws IOException {
            File target = pathToFile(f);
            if (!target.exists()) {
                throw new FileNotFoundException("File " + f + " does not exist");
            }
            return toStatus(target, f);
        }

        @Override
        public FileStatus getFileLinkStatus(Path f) throws IOException {
            return getFileStatus(f);
        }

        @Override
        public FileStatus[] listStatus(Path f) throws IOException {
            File target = pathToFile(f);
            if (!target.exists()) {
                throw new FileNotFoundException("File " + f + " does not exist");
            }
            if (target.isFile()) {
                return new FileStatus[] { toStatus(target, f) };
            }
            File[] children = target.listFiles();
            if (children == null) {
                return new FileStatus[0];
            }
            FileStatus[] out = new FileStatus[children.length];
            for (int i = 0; i < children.length; i++) {
                out[i] = toStatus(children[i], new Path(f, children[i].getName()));
            }
            return out;
        }

        @Override
        public boolean rename(Path src, Path dst) throws IOException {
            File s = pathToFile(src);
            File d = pathToFile(dst);
            if (!s.exists()) {
                return false;
            }
            File parent = d.getParentFile();
            if (parent != null && !parent.exists()) {
                Files.createDirectories(parent.toPath());
            }
            Files.move(s.toPath(), d.toPath(), StandardCopyOption.REPLACE_EXISTING);
            return true;
        }

        @Override
        public boolean delete(Path p, boolean recursive) throws IOException {
            File target = pathToFile(p);
            if (!target.exists()) {
                return false;
            }
            if (target.isFile() || !recursive) {
                return target.delete();
            }
            return deleteRecursively(target);
        }

        private boolean deleteRecursively(File f) {
            File[] children = f.listFiles();
            if (children != null) {
                for (File child : children) {
                    deleteRecursively(child);
                }
            }
            return f.delete();
        }

        @Override
        protected boolean mkOneDirWithMode(Path p, File p2f, FsPermission permission) throws IOException {
            if (p2f.exists()) {
                return p2f.isDirectory();
            }
            boolean created = p2f.mkdirs();
            if (created && permission != null) {
                setPermission(p, permission);
            }
            return created;
        }

        @Override
        public boolean mkdirs(Path f, FsPermission permission) throws IOException {
            File target = pathToFile(f);
            if (target.exists()) {
                return target.isDirectory();
            }
            Files.createDirectories(target.toPath());
            if (permission != null) {
                setPermission(f, permission);
            }
            return target.isDirectory();
        }

        @Override
        protected OutputStream createOutputStreamWithMode(Path f, boolean append, FsPermission permission)
                throws IOException {
            File target = pathToFile(f);
            File parent = target.getParentFile();
            if (parent != null && !parent.exists()) {
                Files.createDirectories(parent.toPath());
            }
            OutputStream out = new FileOutputStream(target, append);
            if (permission != null) {
                setPermission(f, permission);
            }
            return out;
        }

        @Override
        public void setPermission(Path p, FsPermission permission) throws IOException {
            File target = pathToFile(p);
            if (!target.exists() || permission == null) {
                return;
            }
            FsAction u = permission.getUserAction();
            target.setReadable(u.implies(FsAction.READ), false);
            target.setWritable(u.implies(FsAction.WRITE), false);
            target.setExecutable(u.implies(FsAction.EXECUTE), false);
        }

        @Override
        public void setOwner(Path p, String username, String groupname) throws IOException {
            // Local Windows directory ownership does not use POSIX chown.
        }
    }
}
